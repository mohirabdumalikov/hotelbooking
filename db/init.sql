CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE rooms (
    number text PRIMARY KEY,
    type   text NOT NULL
);

CREATE SEQUENCE reservation_id_seq START 101;

CREATE TABLE reservations (
    id          text PRIMARY KEY DEFAULT 'R' || nextval('reservation_id_seq'),
    guest_name  text NOT NULL,
    guest_email text NOT NULL,
    room        text NOT NULL,
    check_in    date NOT NULL,
    check_out   date NOT NULL,
    status      text NOT NULL CHECK (status IN ('Confirmed', 'Cancelled')),
    CHECK (check_out > check_in),
    CONSTRAINT reservations_no_overlap EXCLUDE USING gist (
        room WITH =,
        daterange(check_in, check_out, '[)') WITH &&
    ) WHERE (status = 'Confirmed')
);

CREATE TABLE idempotency_keys (
    key             text PRIMARY KEY,
    request_hash    text NOT NULL,
    reservation_id  text,
    response_body   text,
    response_status int,
    created_at      timestamp with time zone DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO rooms (number, type) VALUES ('R7', 'Standard'), ('R8', 'Deluxe');

-- P12: Replication slot for the read replica
SELECT pg_create_physical_replication_slot('replica_slot', true);