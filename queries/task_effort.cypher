// task_effort.cypher — total effort_years of a set of tasks.
// Inputs: $ids. Outputs: effort.
MATCH (t:Task) WHERE t.id IN $ids RETURN sum(t.effort_years) AS effort
