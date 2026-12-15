/**
 * Server-side proxy: /engine/<path> -> ${RESEARCH_API_URL}/api/<path>
 *
 * Keeps the research API's bearer token (RESEARCH_API_TOKEN) on the server, avoids CORS,
 * and lets a public deployment run read-only (RESEARCH_LAB_READONLY=1 blocks writes).
 */
import { type NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const API = process.env.RESEARCH_API_URL ?? "http://127.0.0.1:8000";
const SAFE_SEGMENT = /^[A-Za-z0-9._-]+$/;

async function forward(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  if (!path.every((s) => SAFE_SEGMENT.test(s) && s !== "..")) {
    return NextResponse.json({ detail: "Invalid path." }, { status: 400 });
  }
  const write = req.method !== "GET";
  if (write && process.env.RESEARCH_LAB_READONLY === "1") {
    return NextResponse.json({ detail: "This deployment is read-only." }, { status: 403 });
  }
  const url = `${API}/api/${path.join("/")}${req.nextUrl.search}`;
  const headers: Record<string, string> = { Accept: req.headers.get("accept") ?? "application/json" };
  if (write) headers["Content-Type"] = "application/json";
  if (process.env.RESEARCH_API_TOKEN) headers.Authorization = `Bearer ${process.env.RESEARCH_API_TOKEN}`;
  try {
    const res = await fetch(url, {
      method: req.method,
      headers,
      body: write && req.method !== "DELETE" ? await req.text() : undefined,
      cache: "no-store",
      signal: AbortSignal.timeout(60_000),
    });
    const outHeaders = new Headers();
    for (const h of ["content-type", "content-disposition"]) {
      const v = res.headers.get(h);
      if (v) outHeaders.set(h, v);
    }
    return new NextResponse(res.body, { status: res.status, headers: outHeaders });
  } catch {
    return NextResponse.json(
      { detail: `Research API unreachable at ${API}. Start it with: uvicorn src.api.app:app --port 8000` },
      { status: 503 },
    );
  }
}

export { forward as GET, forward as POST, forward as DELETE };
