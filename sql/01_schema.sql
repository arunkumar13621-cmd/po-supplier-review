-- Warehouse tables. Typed columns, keys and checks so a bad load fails loudly instead of skewing a report.
CREATE OR REPLACE TABLE po_lines (
    line_id            INTEGER PRIMARY KEY,
    po_no              VARCHAR NOT NULL,
    shipment_no        VARCHAR NOT NULL,
    project_code       VARCHAR,
    country            VARCHAR,
    managed_by         VARCHAR,
    fulfill_via        VARCHAR NOT NULL CHECK (fulfill_via IN ('Direct Drop', 'From RDC')),
    inco_term          VARCHAR,
    shipment_mode      VARCHAR,
    vendor             VARCHAR NOT NULL,
    product_group      VARCHAR,
    item               VARCHAR,
    qty                INTEGER NOT NULL CHECK (qty > 0),
    line_value         DOUBLE NOT NULL CHECK (line_value >= 0),
    pack_price         DOUBLE,
    pq_sent            DATE,
    pq_status          VARCHAR NOT NULL,
    po_sent            DATE,
    po_status          VARCHAR NOT NULL,
    scheduled          DATE NOT NULL,
    delivered          DATE NOT NULL,
    recorded           DATE NOT NULL,
    freight_usd        DOUBLE,
    freight_status     VARCHAR NOT NULL,
    weight_status      VARCHAR NOT NULL
);

CREATE OR REPLACE TABLE shipments (
    shipment_no        VARCHAR PRIMARY KEY,
    fulfill_via        VARCHAR,
    shipment_mode      VARCHAR,
    inco_term          VARCHAR,
    lines              INTEGER,
    goods_value        DOUBLE,
    freight_usd        DOUBLE,
    freight_known      BOOLEAN
);

CREATE OR REPLACE TABLE issues (
    line_id            INTEGER,
    po_no              VARCHAR,
    vendor             VARCHAR,
    rule               VARCHAR NOT NULL,
    issue              VARCHAR NOT NULL,
    field              VARCHAR,
    priority           VARCHAR CHECK (priority IN ('High', 'Medium', 'Low')),
    owner              VARCHAR,
    detail             VARCHAR
);
