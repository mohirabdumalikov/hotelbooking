#!/bin/bash
# Allow the replica to connect for streaming replication
echo "host replication hotel 0.0.0.0/0 scram-sha-256" >> "$PGDATA/pg_hba.conf"