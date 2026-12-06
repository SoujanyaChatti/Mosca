// mark_applied.cypher — record that a task's change is in effect (ground truth, separate from status).
// Inputs: $id. Outputs: none.
MATCH (t:Task {id: $id}) SET t.applied = true
