// terminal_task_of.cypher — the last task of a service's upgrade chain (makes it offer/accept PQ).
// Inputs: $s. Outputs: id.
MATCH (t:Task {terminal: true})-[:TARGETS]->(:Service {name: $s}) RETURN t.id AS id
