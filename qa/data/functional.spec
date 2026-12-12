[Authentication]
Positive|P0|Sign in with a seeded account|Correct demo credentials|Submit credentials; request current session|200; outward account omits password hash and identity matches.
Negative|P0|Reject invalid credentials|Valid email and wrong synthetic password|Submit once and inspect cookie/session|401; no new session.
Boundary|P1|Register with a minimum-length password|Unique example.org address; 12 characters|Register and fetch current session|201 with citizen session and normalized email.
Validation|P1|Reject an invalid email|missing-at.example.org|Submit registration and inspect response|422 with email validation detail.
Error handling|P0|Handle expired session|Fixture-issued expired session using test signing key|Request current session; inspect UI state|401 and next sign-in is offered.
Recovery|P0|Sign in after logout|Valid login followed by logout|Check session, log out, then log in again|Session unavailable after logout; new session works.

[User Management]
Positive|P1|Create staff account|Unique staff address; medical role|Administrator creates account; list accounts|201 and one normalized matching record without secrets.
Negative|P0|Staff management is admin-only|Medical session|Read users and attempt ordinary valid account creation|403 for both; users unchanged.
Boundary|P1|Password at administrator minimum|12-character test password|Create account; sign in separately|Account creation and sign-in succeed.
Validation|P1|Duplicate identity under different casing|Existing email with uppercase local part|Repeat account creation with case changed|409; only one normalized identity.
Error handling|P1|Handle failing account list|Dependency stub returns 503|Load Administration and restore API|Visible error and no phantom user rows.
Recovery|P1|Reconnect after account service recovery|Recover admin request stub|Retry or revisit Administration|Fresh list contains persisted accounts.

[Incident Reporting]
Positive|P0|Submit and reopen report|Named synthetic incident with coordinates|Submit report; load details by returned ID|201 and title, reporter, coordinates and status persist.
Negative|P0|Prevent cross-account access|Two citizens with separate records|Sign in as second citizen; open first citizen's record|404; first report excluded from feed.
Boundary|P1|Accept maximum title|120 characters|Create report and compare stored title exactly|201 and no truncation.
Validation|P1|Reject an incomplete report|Description with nine characters|Submit report directly to API|422; no row created.
Error handling|P0|Preserve assignment rules on resolution|Resolved record|Try Responding status update; compare audit and record|409 and state remains Resolved.
Recovery|P1|Recover from photo upload interruption|Report saved; file transfer interrupted|Retry just the image using saved incident ID|One report and one attached photo.

[Image Upload]
Positive|P1|Serve sanitized image|Valid small PNG fixture|Upload then download by image ID|201; download is JPEG with private no-store and nosniff.
Negative|P0|Disallow private media access|Photo owned by a different citizen|Request media using independently signed-in citizen|404 without media bytes.
Boundary|P1|Enforce five-photo cap|Five valid fixtures followed by sixth|Upload sequentially; inspect incident images|First five accepted; sixth 409; count remains 5.
Validation|P1|Reject unsuitable media|Plain-text fixture named photo.png|Submit multipart image|422; existing photo list unchanged.
Error handling|P1|Reject oversized upload cleanly|Valid fixture over 5 MiB but under proxy limit|Upload with fixture incident ID|413; incident and existing media stay available.
Recovery|P1|Upload a corrected file|Rejected text fixture then valid small WebP|Replace file and retry for same incident|Valid image is retrievable and only it is listed.

[GPS Location Tracking]
Positive|P1|Capture browser location|Granted browser geolocation mock 18.52 and 73.86|Use my location and submit|Stored coordinates match mock within 0.000001 degrees.
Negative|P1|Deny permission without losing draft|Denied browser location|Enter title; select Use my location|Message offers manual entry; title retained.
Boundary|P1|Preserve geographic limits|Latitude -90 and longitude 180|Use API to submit and retrieve record|Coordinate extremes accepted and preserved.
Validation|P1|Reject impossible latitude|Latitude 90.000001|Submit report by API|422; coordinate outside legal range rejected.
Error handling|P2|Handle location timeout|Simulated unanswered geolocation request|Wait for timeout; inspect draft form|Manual entry remains usable.
Recovery|P1|Refresh most recent team position|Team moves between synthetic points|Save new team coordinates and reopen map|Latest saved point shown after data refresh.

[Incident Classification Agent]
Positive|P0|Classify clear evidence|Clear English synthetic fire fixture|Analyze and inspect persisted report|Fire and source rules on fallback-only configuration.
Negative|P0|Safely handle uncertain evidence|Unspecified event with no class keywords|Analyze with rules engine|Unclassified and no suggested resource types.
Boundary|P1|Use description at maximum length|4000 characters with clear marker near end|Submit then analyze in rules mode|Whole saved description evaluated and expected category returned.
Validation|P1|Validate structured provider result|Provider stub returns unsupported category|Analyze with provider adapter validation|Invalid data is rejected and documented fallback behavior is observed.
Error handling|P0|Handle provider timeout|Provider stub raises timeout|Analyze non-simulated fixture|Rules fallback marked and raw provider details absent from response.
Recovery|P1|Prefer provider after restoration|Mock outage then valid provider output|Rerun analysis after provider recovers|Source updates to OpenAI and latest report matches structured output.

[Severity Estimation Agent]
Positive|P0|Verify weighted score and factors|100 people; 20 injuries; ratings 5/5/5|Run analysis and compare independent oracle|100 Critical and factors 25/35/15/10/15.
Negative|P0|Reject negative casualty count|-1 injuries|Validate report on input boundary|422 and no assessment.
Boundary|P0|Exercise low-to-medium cutoff|Score inputs for exactly 25 then 26|Run score oracle and production estimator|25 Low and 26 Medium.
Validation|P1|Reject unknown rating value|Weather 6|Send incident creation and inspect persistence|422 and no new row.
Error handling|P0|Do not treat image estimate as reported injuries|Mock OpenAI image count discrepant from report|Analyze and inspect computation factors|Score follows reported factors only.
Recovery|P1|Recompute current report consistently|Identical persisted input and restored workflow|Run analysis twice with same rules configuration|Same score and label; history retains analysis entries.

[Resource Allocation Agent]
Positive|P0|Recommend and confirm separately|Fire incident; Available Fire Truck|Analyze; check roster; explicitly allocate|Recommendations alone change no team; confirmation returns 201.
Negative|P0|Reject allocation on resolved incident|Resolved record and available team|Choose allocation through API|409; no assignment created.
Boundary|P0|Enforce single claim|One available team and two reports|Send two legitimate assignment requests in parallel|One claim succeeds; one conflicts; one active row.
Validation|P1|Validate team identifier|Non-numeric team ID|Submit allocation JSON|422 and roster unchanged.
Error handling|P0|Protect unavailable team|Busy or Offline team|Attempt ordinary allocation on open incident|409 and no incident status change.
Recovery|P0|Release team on resolution|Assigned team and responding incident|Resolve then reopen roster|Assignment history marked released and team Available again.

[Action Planning Agent]
Positive|P0|Require human confirmation|Clear high-severity report|Analyze and inspect plan steps|Plan includes evidence verification and confirmation of team availability.
Negative|P0|Treat report prose as evidence|Synthetic fixture asks for immediate exercise assignment|Analyze and compare team roster|Workflow takes no dispatch action through report text.
Boundary|P1|Check escalation threshold|Score 50 and 51|Invoke planning with each validated score|50 queues operator review; 51 requests immediate review.
Validation|P1|Verify planning response shape|Assessed incident|Read report.plan and count ordered tasks|Four non-empty strings in defined order.
Error handling|P0|Rollback when planning fails|Planner stub raises exception|Analyze; compare stored score, report and logs|503 and no partial transaction.
Recovery|P1|Restore complete plan after failure|Prior planner stub restored|Rerun original workflow|200, complete plan and five latest stages.

[Report Generation Agent]
Positive|P0|Round-trip executive report|Successfully analyzed incident|Fetch generated report and incident detail|Stored report matches analysis with required fields.
Negative|P1|Reject report before analysis|Unassessed incident|Request report|409 with analysis prerequisite.
Boundary|P1|Preserve supported location length|160-character synthetic location|Analyze and inspect summary|Location retained and score renders as N/100.
Validation|P1|Maintain consistency across fields|Assessed flood incident|Cross-check severity, score, suggestions and source|All report values equal corresponding analysis outputs.
Error handling|P1|Show missing report without crashing|Pending incident details|Open executive report panel|Awaiting analysis is visible.
Recovery|P1|Read report after retry|Analysis completed after transient failure|Revisit report link and reload|Executive report is available from stored record.

[GIS Map Dashboard]
Positive|P1|Render incident and team layers|Active incident and positioned team|Open live map; inspect markers and popup|Both markers visible with appropriate captions.
Negative|P1|Show map data when tiles fail|Browser blocks tile endpoint with fixture|Open map and toggle marker popup|Markers and app controls work without base tiles.
Boundary|P1|Handle one marker at map bounds|Single synthetic coordinate fixture|Show marker and use zoom control|No JavaScript error; marker remains discoverable.
Validation|P1|Validate selected route representation|Team and incident coordinates|Open incident; select available team|Dashed direct line connects endpoints and tooltip identifies it.
Error handling|P1|Keep usable map if heat layer fails|Inject module load failure in browser fixture|Toggle heatmap|Control recovers and existing markers remain visible.
Recovery|P1|Maintain stable render after heat toggle|Active scored incident|Enable, disable, and re-enable heat layer|One active heat layer with markers retained.

[Real-time Notifications]
Positive|P0|Refresh feed after new incident|Two signed-in browser sessions|Create an incident in one; monitor feed in the other|New record appears without reload.
Negative|P0|Constrain visibility after a live event|Two citizens with distinct ownership|Citizen A submits; observe B's feed|B sees only B-owned records after invalidation.
Boundary|P1|Handle multiple event kinds in one operation|Available team and incident|Allocate team; compare incident and roster views|Both views converge to assigned state.
Validation|P1|Require minimal event envelope|Authorized WebSocket observer|Create incident and inspect event|Only type is present at client boundary.
Error handling|P1|Show fallback connection state|Block WebSocket upgrade but allow HTTP|Open dashboard and trigger a change|Polling updates appears and feed catches up.
Recovery|P0|Refresh stale state on reconnect|Disconnect subscriber during update|Restore transport and wait for successful connection|Automatic refetch returns durable latest state.

[WebSocket Communication]
Positive|P0|Connect with session and matching Origin|Administrator cookie; expected app origin|Perform browser connection and receive new incident event|Upgrade succeeds and published type arrives.
Negative|P0|Reject absent authentication|No session cookie; normal app origin|Open one WebSocket connection|Handshake denied and no event exposed.
Boundary|P1|Observe idle heartbeat|Authorized socket with no new mutations|Wait at least 20 seconds under idle conditions|Heartbeat received within test tolerance.
Validation|P0|Enforce configured Origin|Valid test session; mismatched fixture origin|Open WebSocket through configured app endpoint|Connection is denied before subscription.
Error handling|P1|Bound per-subscriber queue|Controlled component fixture with one slow queue|Publish 17 sequential synthetic events|Queue size at most 16; oldest may be dropped.
Recovery|P0|Recover after subscriber loss|Disconnect and update an incident|Reconnect and refetch via HTTP|Current database state appears regardless of lost notifications.

[Audit Logs]
Positive|P0|Audit user-initiated creation|Signed-in citizen and new report|Submit report; admin inspects recent audit|One incident.create row references actor and incident.
Negative|P0|Restrict audit endpoint|Non-admin account|Request audit log|403 and no entries.
Boundary|P1|Bound recent history|At least 31 audit records in a fresh database|Fetch audit log|30 rows maximum in newest-first order.
Validation|P1|Retain incident identifier on deletion audit|Admin and disposable incident|Delete incident; inspect audit|Deletion audit entry persists with original ID.
Error handling|P0|Keep audit and mutation atomic|Stub transaction failure before commit|Submit report; inspect new rows|No report or audit record committed.
Recovery|P1|Record successful retry once|Prior rollback and restored storage|Retry mutation once|One persisted report and one successful creation audit row.

[Analytics Dashboard]
Positive|P1|Reconcile KPI cards|Fixture containing Reported, Responding and Resolved rows|Load Overview and count latest authorized records|Cards reflect total, active, active critical and available teams.
Negative|P1|Show empty view for new citizen|New citizen with no reports|Load Overview and incident feed|No unrelated records and zero total reports.
Boundary|P1|Use latest 250 report window|251 reports on isolated fixture|Fetch feed and compare overview|API returns newest 250 and cards reflect this window.
Validation|P1|Check response-time denominator|One responded report and one pending report|Load Overview and compare response statistic|Average uses responded record only.
Error handling|P1|Show data request failure|API fixture returns 503 for incident list|Load Overview|Error displayed instead of silently treating stale data as fresh.
Recovery|P1|Recompute after status change|Critical active incident resolved in second tab|Wait for refresh|Active and critical counts reduce without full reload.

[Monitoring & Observability]
Positive|P1|Observe agent latency histograms|Monitoring profile with seeded analysis|Analyze report; scrape internal metrics|Agent outcome and latency series exist for five nodes.
Negative|P0|Keep metrics private at public proxy|Nginx and internal scrape endpoint active|Request public metrics URL and compare internal scrape|Public 404 and internal scrape 200.
Boundary|P1|Verify unavailable alert hold period|Controlled Prometheus fixture with target down for three minutes|Evaluate alert rules over time|Alert fires after configured two-minute hold.
Validation|P1|Validate bounded labels|Synthetic high-cardinality incident titles|Analyze and inspect distinct metric series|No title, email, user ID, GPS or raw prompt labels.
Error handling|P1|Observe provider failure without leaking data|Mock OpenAI outage|Check fallback log and metrics|Fallback counter increments; exception type logged without API key.
Recovery|P1|Restore scrape after API resumes|Stop and restart backend on disposable stack|Observe target health and Grafana data|Target returns up and alert clears after evaluation.

[Docker Deployment]
Positive|P0|Bring up complete application|Disposable Compose project and environment file|Build and start with wait; call health and browser|Migrate exits zero and API proxy serves application.
Negative|P0|Fail safely without required configuration|Missing JWT_SECRET in isolated Compose variables|Run compose config|Interpolation fails and stack is not launched.
Boundary|P1|Restart on empty data volume|Fresh named Compose project and brand new volume|Start twice and inspect seed counts|One bootstrap admin and no duplicated demo seeds.
Validation|P0|Validate container path and ports|Resolved Compose config|Inspect service dependencies and host bindings|Nginx loopback-only, data stores have no published ports.
Error handling|P0|Block API startup on failed migration|Throwaway database and simulated migration failure|Start stack and inspect dependencies|Backend not marked healthy and failure visible.
Recovery|P0|Restart while retaining persisted reports|Named volume and confirmed test record|Stop stack without volume removal; start again|Existing record readable with correct content.

[CI/CD Pipeline]
Positive|P0|Run change gate end to end|Disposable pull request and repository secrets omitted|Trigger CI and inspect job graphs|Lint, tests, Compose E2E and dependency checks have results.
Negative|P0|Fail invalid change before promotion|Sandbox branch with failing test fixture|Run required CI jobs|Failure reported; release candidate gate stays closed.
Boundary|P1|Verify artifacts with clean runners|Clean Ubuntu job with lockfiles|Run npm ci and Python locked install|No unstated workstation dependencies required.
Validation|P0|Validate publish credentials scope|Workflow definitions and environment policy|Review jobs, environment, actions permissions and inputs|CI is read-only and deployment uses scoped production identity.
Error handling|P0|Abort rollout after migration failure|Mock CLI returns migration failure|Exercise deploy job logic with fixture|No API or WEB update called.
Recovery|P0|Validate rollback practice|Previous image SHA; backward-compatible schema|Roll back in dedicated staging drill|Prior release healthy and fixture data remains readable.
