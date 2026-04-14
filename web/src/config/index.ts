/**
 * config/index.ts — Environment variable loading for the Express server.
 * All env vars are read here. No process.env calls outside this module.
 */

function requireEnv(name: string): string {
  const val = process.env[name];
  if (!val) {
    throw new Error(`Missing required environment variable: ${name}`);
  }
  return val;
}

function optionalEnv(name: string, defaultValue: string): string {
  return process.env[name] ?? defaultValue;
}

export const config = {
  /** Port this Express server listens on. */
  port: parseInt(optionalEnv("WEB_PORT", "3001"), 10),

  /** Base URL of the Python agent engine. */
  agentEngineUrl: optionalEnv("AGENT_ENGINE_URL", "http://localhost:8000"),

  /** Allowed CORS origins for browser clients. */
  corsOrigins: optionalEnv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3001")
    .split(",")
    .map((s) => s.trim()),

  /** Node environment. */
  nodeEnv: optionalEnv("NODE_ENV", "development"),

  /** Langfuse host URL (passed through to client for dashboard link). */
  langfuseHost: optionalEnv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
} as const;

// Validate required vars at startup in production
if (config.nodeEnv === "production") {
  requireEnv("AGENT_ENGINE_URL");
}
