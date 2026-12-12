# API contract and execution

Run [the collection](ResQAI.postman_collection.json) in order against a fresh loopback demo instance. Set `base_url` and the demo administrator credentials, and use a fresh cookie jar. The collection generates a synthetic citizen and deletes its generated incident. Reset the disposable database to clear the fixture account. Keep raw Newman output private because headers and bodies can contain credentials.

| Requested | Current contract |
| --- | --- |
| POST /auth/register and POST /auth/login | Implemented. Registration creates a citizen session |
| POST /auth/refresh | Absent. Expired sessions require a new sign-in |
| POST /incident and GET/PUT/DELETE /incident/{id} | Implemented. PUT updates status |
| POST /analyze and POST /severity | POST /analyze/{id} estimates severity in the full workflow. No standalone severity endpoint |
| POST /allocate | POST /allocate/{id} confirms a named team's assignment |
| POST /report | POST /generate-report/{id} returns the stored assessment |
| GET /dashboard | Dashboard aggregates GET /incident and GET /resources |

The collection asserts roles, sessions, response headers, content types, schema fields, malformed input, origin policy and repeated assignment conflicts. Pytest tests file handling and rollback/retry. Verify edge rate limits through a disposable Nginx instance. The direct API lane bypasses edge policy. For timeout testing, use a controlled dependency stub and check durable results before retrying. Incident creation has no idempotency key, so reconcile uncertain submissions by reviewing stored incidents. [Postman collection compatibility](https://learning.postman.com/docs/use/use-collections/collections-schemas/).
