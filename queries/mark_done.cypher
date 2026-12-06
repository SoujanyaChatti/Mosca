// mark_done.cypher — set status 'done' on tasks.
// Inputs: $ids. Outputs: none.
UNWIND $ids AS id MATCH (t:Task {id: id}) SET t.status = 'done'
