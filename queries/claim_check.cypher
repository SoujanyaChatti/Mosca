// claim_check.cypher — state of tasks about to be claimed, plus their undone coupled partners.
// Inputs: $ids. Outputs: id, status, owner, coupled.
MATCH (t:Task) WHERE t.id IN $ids
OPTIONAL MATCH (t)-[:COUPLED_WITH]-(k:Task) WHERE k.status <> 'done'
RETURN t.id AS id, t.status AS status, t.owner AS owner, collect(DISTINCT k.id) AS coupled
