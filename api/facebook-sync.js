const crypto = require("crypto");

function safeEqual(a, b) {
  if (!a || !b) return false;
  const bufA = Buffer.from(String(a), "utf8");
  const bufB = Buffer.from(String(b), "utf8");
  if (bufA.length !== bufB.length) return false;
  return crypto.timingSafeEqual(bufA, bufB);
}

/** @vercel/node — CommonJS handler for static-site + /api routes */
module.exports = async function handler(req, res) {
  try {
    if (req.method !== "POST") {
      res.setHeader("Content-Type", "application/json");
      res.statusCode = 405;
      res.end(JSON.stringify({ error: "Method not allowed" }));
      return;
    }

    const secret = req.headers["x-sync-secret"] || "";
    const authHeader = req.headers.authorization || "";
    const cronSecret = process.env.CRON_SECRET || process.env.SYNC_SECRET || "";
    const authorized =
      (cronSecret && safeEqual(authHeader, "Bearer " + cronSecret)) ||
      (process.env.SYNC_SECRET && safeEqual(secret, process.env.SYNC_SECRET));

    if (!authorized) {
      res.setHeader("Content-Type", "application/json");
      res.statusCode = 401;
      res.end(JSON.stringify({ error: "Unauthorized" }));
      return;
    }

    const githubToken = process.env.GITHUB_TOKEN;
    const githubRepo = process.env.GITHUB_REPO;

    if (githubToken && githubRepo) {
      const response = await fetch("https://api.github.com/repos/" + githubRepo + "/dispatches", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + githubToken,
          Accept: "application/vnd.github+json",
          "Content-Type": "application/json",
          "User-Agent": "fengshui-balance-sync",
        },
        body: JSON.stringify({ event_type: "facebook-sync" }),
      });

      if (!response.ok) {
        const detail = await response.text();
        console.error("GitHub dispatch failed:", response.status, detail);
        res.setHeader("Content-Type", "application/json");
        res.statusCode = 502;
        res.end(JSON.stringify({ error: "GitHub dispatch failed" }));
        return;
      }

      res.setHeader("Content-Type", "application/json");
      res.statusCode = 200;
      res.end(
        JSON.stringify({
          ok: true,
          queued: true,
          message: "Facebook sync queued on GitHub Actions",
        })
      );
      return;
    }

    res.setHeader("Content-Type", "application/json");
    res.statusCode = 200;
    res.end(
      JSON.stringify({
        ok: true,
        queued: false,
        message: "Sync dispatch is not configured.",
      })
    );
  } catch (error) {
    console.error("facebook-sync handler error:", error);
    res.setHeader("Content-Type", "application/json");
    res.statusCode = 500;
    res.end(JSON.stringify({ error: "Internal server error" }));
  }
};
