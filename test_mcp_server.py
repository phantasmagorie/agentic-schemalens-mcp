import asyncio
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import asynccontextmanager
from importlib.util import find_spec
from pathlib import Path

from case_agent import FIXTURE, verify

SCRIPT = Path(__file__).resolve().with_name("schemalens_mcp.py")


@asynccontextmanager
async def connect(runs_dir):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    process = StdioServerParameters(
        command=sys.executable, args=["-B", str(SCRIPT), "--runs-dir", str(runs_dir)]
    )
    async with stdio_client(process) as (reader, writer):
        async with ClientSession(reader, writer) as client:
            await client.initialize()
            yield client


class MCPConfigTests(unittest.TestCase):
    def test_print_config_preserves_interpreter_and_expands_user_run_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            command = [sys.executable, "-B", str(SCRIPT), "--print-config"]
            for extra, expected in [
                ([], [str(SCRIPT)]),
                (["--runs-dir", "case logs"],
                 [str(SCRIPT), "--runs-dir", str((Path(directory) / "case logs").resolve())]),
            ]:
                result = subprocess.run(
                    [*command, *extra], cwd=directory, capture_output=True, text=True, check=True
                )
                config = json.loads(result.stdout)["mcpServers"]["agentic-schemalens-mcp"]
                self.assertEqual(config, {"command": sys.executable, "args": expected})
                self.assertFalse(result.stderr)
            self.assertEqual(list(Path(directory).iterdir()), [])


@unittest.skipUnless(find_spec("mcp"), "install requirements-mcp.txt for the MCP transport tests")
class MCPTransportTests(unittest.IsolatedAsyncioTestCase):
    async def invoke(self, client, tool, **arguments):
        reply = await client.call_tool(tool, arguments)
        self.assertFalse(reply.is_error, reply.content)
        return reply.structured_content

    async def finish(self, client, run_id, chosen):
        async def call(tool, **args):
            return await self.invoke(client, tool, run_id=run_id, **args)

        catalog = await call("inspect_catalog")
        self.assertEqual(set(catalog["result"]["tables"]), {"DX03", "EV02", "PT01"})
        for source, target, matches in [
            ("DX03.REF_A", "EV02.EV_ID", 9),
            ("DX03.REF_B", "EV02.EV_ID", 3),
            ("EV02.PT_REF", "PT01.PT_ID", 8),
        ]:
            profile = await call("profile_relationship", source=source, target=target)
            self.assertEqual(profile["result"]["matched"], matches)
            self.assertIn("LEFT JOIN", profile["sql"][0]["sql"])
        orphan = await call("sample_orphans", source=chosen, target="EV02.EV_ID")
        self.assertTrue(orphan["result"]["orphans"])
        verdict = await call(
            "conclude_investigation", candidate=chosen, target="EV02.EV_ID",
            declared_source="EV02.PT_REF", declared_target="PT01.PT_ID",
            reasoning="The catalog confirms the patient key. A diagnosis join is a hypothesis.",
            owner_question="Which visit does this field identify?",
        )
        self.assertEqual(verdict["event"]["result"]["status"], "candidate")
        self.assertEqual(verdict["verification"]["candidate"], chosen)
        self.assertTrue(verdict["verification"]["verified"])

    async def test_two_stdio_clients_produce_independent_replayable_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            runs = Path(directory)
            async with connect(runs) as left, connect(runs) as right:
                result = await left.list_tools()
                self.assertEqual(
                    {tool.name for tool in result.tools},
                    {"start_investigation", "inspect_catalog", "profile_relationship",
                     "sample_orphans", "conclude_investigation"},
                )
                first, second = await asyncio.gather(
                    self.invoke(left, "start_investigation"),
                    self.invoke(right, "start_investigation"),
                )
                self.assertNotEqual(first["run_id"], second["run_id"])
                await asyncio.gather(
                    self.finish(left, first["run_id"], "DX03.REF_A"),
                    self.finish(right, second["run_id"], "DX03.REF_B"),
                )
                closed = await right.call_tool("inspect_catalog", {"run_id": first["run_id"]})
                self.assertTrue(closed.is_error)

            for details, chosen in [(first, "DX03.REF_A"), (second, "DX03.REF_B")]:
                trace = runs / details["trace_file"]
                self.assertEqual(trace.parent.name, details["run_id"])
                self.assertEqual(verify(trace, FIXTURE)["candidate"], chosen)
                self.assertEqual(len(json.loads(trace.read_text())["events"]), 7)

    async def test_invalid_id_and_unknown_field_leave_trace_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            async with connect(Path(directory)) as client:
                rejected = await client.call_tool("inspect_catalog", {"run_id": "../elsewhere"})
                self.assertTrue(rejected.is_error)
                info = await self.invoke(client, "start_investigation")
                run_id = info["run_id"]
                await self.invoke(client, "inspect_catalog", run_id=run_id)
                trace = Path(directory) / info["trace_file"]
                before = trace.read_bytes()
                invalid = await client.call_tool("profile_relationship", {
                    "run_id": run_id, "source": "DX03.UNKNOWN", "target": "EV02.EV_ID"
                })
                self.assertTrue(invalid.is_error)
                self.assertEqual(trace.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
