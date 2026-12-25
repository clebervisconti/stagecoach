// Serves the Sign in with Apple domain-association file from the deploy env.
// Set APPLE_DOMAIN_ASSOCIATION to the contents of the file Apple offers when
// the Services ID domain is configured. Unset returns 404.

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export function GET(): Response {
  const body = (process.env["APPLE_DOMAIN_ASSOCIATION"] || "").trim();
  if (!body) {
    return new Response("Not found", { status: 404 });
  }
  return new Response(body, {
    status: 200,
    headers: {
      "content-type": "text/plain; charset=utf-8",
      "cache-control": "no-store",
    },
  });
}
