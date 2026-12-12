# Defensive security assessment

The 200 checks cover authorization and ownership, session policy, origins, database and template input handling, media handling, outbound connections, response headers, deployment and recovery. They use benign fixtures, source review and documented control assertions. They exclude exploit payloads, attack reproduction and offensive automation. [OWASP Top 10:2025](https://top10.owasp.org/2025/).

| Design observation | Evidence | Production action |
| --- | --- | --- |
| Logout clears the browser cookie. Server-side revocation is absent | Backend auth routes and token verification | Agree on session lifetime and revocation requirements |
| Self-registration accepts an asserted email address | Public registration validator and unit/contract checks | Decide identity and abuse controls before relying on email ownership |
| Login and signup throttling are configured at Nginx | Edge configuration. The direct API run did not exercise it | Verify the rate policy and client identity through the actual gateway |
| Origin policy is enforced in the API and WebSocket handshake | Local origin and browser connection checks | Repeat on HTTPS through the release proxy |
| Models, logging and tiles can carry operational context outside the app | Review of provider inputs, metric labels, evidence and map configuration | Establish provider, privacy and retention rules and test configured export boundaries |

These are design observations and control checks. Production security certification and penetration testing were outside execution scope.
