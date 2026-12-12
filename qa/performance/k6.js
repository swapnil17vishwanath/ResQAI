import http from "k6/http";
import { check, sleep } from "k6";
import { Trend } from "k6/metrics";

const base = __ENV.RESQAI_API || "http://127.0.0.1:8012/api";
if (!/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?\/api$/.test(base)) {
  throw new Error("Use a disposable loopback QA instance.");
}
const users = Number(__ENV.QA_VUS || 100);
const tiers = [1, 100, 500, 1000, 5000, 10000];
if (!tiers.includes(users) || (users > 100 && __ENV.QA_CAPACITY_RUN !== "1")) {
  throw new Error("Choose a supported tier; tiers above 100 require QA_CAPACITY_RUN=1.");
}
const ttfb = new Trend("qa_time_to_first_byte", true);
export const options = {
  maxRedirects: 0,
  scenarios: { operator_reads: {
    executor: "ramping-vus", startVUs: 0,
    stages: [{ duration: "30s", target: users }, { duration: __ENV.QA_HOLD || "2m", target: users },
      { duration: "20s", target: 0 }],
    gracefulRampDown: "10s",
  } },
  thresholds: {
    http_req_failed: [{ threshold: "rate<0.01", abortOnFail: true, delayAbortEval: "30s" }],
    http_req_duration: ["p(95)<500", "p(99)<1000"],
    checks: ["rate>0.99"],
  },
};

export function setup() {
  if (!__ENV.QA_PASSWORD) throw new Error("Set QA_PASSWORD for the disposable demo account.");
  const response = http.post(base + "/auth/login", JSON.stringify({
    email: __ENV.QA_EMAIL || "operator@resqai.local", password: __ENV.QA_PASSWORD,
  }), { headers: { "Content-Type": "application/json" }, timeout: "10s" });
  const session = response.cookies.resqai_session?.[0]?.value;
  if (response.status !== 200 || !session) throw new Error("QA session initialization failed");
  return { session };
}

export default function ({ session }) {
  const choice = Math.random();
  const path = choice < 0.65 ? "/incident" : choice < 0.9 ? "/resources" : "/health";
  const response = http.get(base + path, {
    cookies: { resqai_session: session }, timeout: "3s", tags: { name: "GET " + path },
  });
  ttfb.add(response.timings.waiting, { route: path });
  check(response, { "API status 200": result => result.status === 200 });
  sleep(0.8 + Math.random() * 0.4);
}
