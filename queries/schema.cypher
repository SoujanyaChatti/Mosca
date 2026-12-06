// schema.cypher — uniqueness constraints and indexes for the Mosca graph.
// Inputs: none. Outputs: none. Run once on an empty store (statements separated by ';').
CREATE CONSTRAINT service_name IF NOT EXISTS FOR (n:Service) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT runtime_id IF NOT EXISTS FOR (n:Runtime) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT tlslib_id IF NOT EXISTS FOR (n:TlsLib) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT group_name IF NOT EXISTS FOR (n:Group) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT connection_id IF NOT EXISTS FOR (n:Connection) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT dataasset_name IF NOT EXISTS FOR (n:DataAsset) REQUIRE n.name IS UNIQUE;
CREATE CONSTRAINT cryptoasset_id IF NOT EXISTS FOR (n:CryptoAsset) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT task_id IF NOT EXISTS FOR (n:Task) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT agent_id IF NOT EXISTS FOR (n:Agent) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT evidence_id IF NOT EXISTS FOR (n:Evidence) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT falsedone_id IF NOT EXISTS FOR (n:FalseDone) REQUIRE n.id IS UNIQUE;
CREATE INDEX task_status IF NOT EXISTS FOR (n:Task) ON (n.status);
CREATE INDEX connection_state IF NOT EXISTS FOR (n:Connection) ON (n.state)
