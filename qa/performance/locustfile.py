"""Headless Locust workload for authenticated, read-only QA traffic."""
import os
from urllib.parse import urlsplit

import requests
from locust import FastHttpUser, LoadTestShape, between, events, task

TIERS = (1, 100, 500, 1000, 5000, 10000)
SESSION_COOKIE = "resqai_session"
session_value = None


@events.test_start.add_listener
def initialize_session(environment, **_kwargs):
    global session_value
    hostname = urlsplit(environment.host or "")
    if hostname.scheme != "http" or hostname.hostname not in ("127.0.0.1", "localhost") or hostname.path not in ("/api", "/api/"):
        environment.process_exit_code = 2
        environment.runner.quit()
        return
    response = requests.post(
        environment.host.rstrip("/") + "/auth/login",
        json={"email": os.getenv("QA_EMAIL", "operator@resqai.local"), "password": os.environ["QA_PASSWORD"]},
        timeout=10,
        allow_redirects=False,
    )
    response.raise_for_status()
    session_value = response.cookies[SESSION_COOKIE]


class OperatorReads(FastHttpUser):
    wait_time = between(0.8, 1.2)
    network_timeout = 3.0
    connection_timeout = 3.0

    def read(self, path):
        with self.client.get(path, headers={"Cookie": f"{SESSION_COOKIE}={session_value}"},
                             allow_redirects=False, catch_response=True, name=path) as response:
            if response.status_code != 200:
                response.failure(f"Expected HTTP 200, received {response.status_code}")

    @task(65)
    def incidents(self):
        self.read("/incident")

    @task(25)
    def resources(self):
        self.read("/resources")

    @task(10)
    def health(self):
        self.read("/health")


class CapacityTier(LoadTestShape):
    def tick(self):
        users = int(os.getenv("QA_VUS", "100"))
        if users not in TIERS or (users > 100 and os.getenv("QA_CAPACITY_RUN") != "1"):
            raise ValueError("Choose a supported QA tier and opt in above 100 users.")
        elapsed = self.get_run_time()
        rate = max(users / 30, 1)
        if elapsed < 150:
            return users, rate
        if elapsed < 170:
            return 1, max(users / 20, 1)
        return None
