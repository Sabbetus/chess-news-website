// Fetch proxy for the news pipeline (GitHub's runners get 403 from
// Chess.com and Reddit). GET /?url=<encoded URL> with the header
// "X-Proxy-Key: <PROXY_KEY secret>". Only the hosts below are allowed, so
// the Worker can't be used as an open proxy.
const ALLOWED_HOSTS = new Set([
  "www.chess.com",
  "www.reddit.com",
  "old.reddit.com",
]);

const USER_AGENT =
  "Mozilla/5.0 (compatible; ChessHeraldBot/1.0; +https://chessherald.com/contact/)";

export default {
  async fetch(request, env) {
    if (request.method !== "GET") return new Response("GET only", { status: 405 });
    if (!env.PROXY_KEY || request.headers.get("X-Proxy-Key") !== env.PROXY_KEY) {
      return new Response("forbidden", { status: 403 });
    }
    const target = new URL(request.url).searchParams.get("url");
    let url;
    try {
      url = new URL(target);
    } catch {
      return new Response("bad url", { status: 400 });
    }
    if (url.protocol !== "https:" || !ALLOWED_HOSTS.has(url.hostname)) {
      return new Response("host not allowed", { status: 400 });
    }
    const upstream = await fetch(url.toString(), {
      headers: {
        "User-Agent": request.headers.get("X-Upstream-User-Agent") || USER_AGENT,
        Accept: request.headers.get("Accept") || "*/*",
      },
      redirect: "follow",
    });
    const headers = new Headers();
    headers.set("Content-Type", upstream.headers.get("Content-Type") || "application/octet-stream");
    headers.set("X-Upstream-Status", String(upstream.status));
    return new Response(upstream.body, { status: upstream.status, headers });
  },
};
