// task_progress.cypher — work tasks (excluding vendor waits) done vs total.
// Inputs: none. Outputs: n, done.
MATCH (t:Task) WHERE t.kind <> 'vendor_wait'
RETURN count(t) AS n, sum(CASE WHEN t.status = 'done' THEN 1 ELSE 0 END) AS done
