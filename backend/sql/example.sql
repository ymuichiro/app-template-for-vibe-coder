-- Example only. Use driver-specific bound parameters in Python.
SELECT
    id,
    owner_id
FROM documents
WHERE owner_id = :owner_id
ORDER BY id
LIMIT 100;
