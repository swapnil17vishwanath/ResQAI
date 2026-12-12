export default {
  testEnvironment: "node",
  testMatch: ["**/tests/unit/*.test.mjs"],
  collectCoverageFrom: ["lib/format.mjs"],
  modulePathIgnorePatterns: ["<rootDir>/.next/"],
};
