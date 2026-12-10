-- Entirely synthetic. Codes and identifiers are invented for this exercise.
CREATE TABLE PT01 (
    PT_ID INTEGER PRIMARY KEY,
    REGION_CODE TEXT NOT NULL
);
CREATE TABLE EV02 (
    EV_ID INTEGER PRIMARY KEY,
    PT_REF INTEGER NOT NULL REFERENCES PT01 (PT_ID),
    SERVICE_CODE TEXT NOT NULL
);
CREATE TABLE DX03 (
    DX_ID INTEGER PRIMARY KEY,
    REF_A INTEGER,
    REF_B INTEGER,
    DX_CODE TEXT NOT NULL
);

INSERT INTO PT01 VALUES
    (11, 'N'), (12, 'E'), (13, 'S'), (14, 'W'), (15, 'N');

INSERT INTO EV02 VALUES
    (1001, 11, 'U1'), (1002, 11, 'U2'), (1003, 12, 'U3'),
    (1004, 13, 'U1'), (1005, 14, 'U2'), (1006, 14, 'U1'),
    (1007, 15, 'U3'), (1008, 15, 'U2');

-- Each candidate has ten populated values and one missing value.
-- Repeated values represent separate diagnosis rows.
INSERT INTO DX03 VALUES
    (21, 1001, 1001, 'X-01'), (22, 1001, 7002, 'X-02'),
    (23, 1002, 7003, 'X-03'), (24, 1003, 1004, 'X-02'),
    (25, 1004, 7005, 'X-04'), (26, 1005, 7006, 'X-03'),
    (27, 1006, 1007, 'X-01'), (28, 1007, 7008, 'X-05'),
    (29, 1008, 7009, 'X-03'), (30, 9999, 7010, 'X-02'),
    (31, NULL, NULL, 'X-04');
