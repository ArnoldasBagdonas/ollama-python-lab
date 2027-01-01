"""Open WebUI tool for public web search and text from public pages."""

import asyncio
import json
import logging

MAX_PAGE_BYTES = 512 * 1024
MAX_PAGE_CHARS = 20_000
log = logging.getLogger(__name__)


class Tools:
    async def search_web(self, query: str, __request__=None, __user__=None) -> str:
        """Search the public web and return result titles, URLs, and snippets.

        :param query: Search terms or a question about public information.
        """
        from open_webui.models.config import Config
        from open_webui.models.users import UserModel
        from open_webui.routers.retrieval import search_web

        if not query.strip():
            return json.dumps({"error": "Enter a search query."})
        try:
            engine = await Config.get("web.search.engine") or "duckduckgo"
            user = UserModel(**__user__) if __user__ else None
            results = await search_web(__request__, engine, query, user)
            return json.dumps([
                {"title": result.title, "url": result.link, "snippet": result.snippet}
                for result in (results or [])[:5]
            ], ensure_ascii=False)
        except Exception as error:
            log.warning("Internet search failed (%s)", type(error).__name__)
            return json.dumps({"error": "The web search provider could not complete the search."})

    async def fetch_page(self, url: str) -> str:
        """Fetch readable text from a public HTTP(S) page and return the final source URL.

        :param url: The full public web page URL.
        """
        from aiohttp import ClientError
        from open_webui.retrieval.web.utils import ENABLE_LOCAL_WEB_FETCH, validate_url

        if ENABLE_LOCAL_WEB_FETCH:
            return json.dumps({"error": "Public page fetching requires Open WebUI's local URL blocking."})
        try:
            async with asyncio.timeout(20):
                result = await _fetch_page(url, validate_url)
            return json.dumps(result, ensure_ascii=False)
        except (ValueError, ClientError, TimeoutError, LookupError) as error:
            log.warning("Internet page fetch failed (%s)", type(error).__name__)
            return json.dumps({"error": "Could not read the URL as a public web page."})


async def _fetch_page(url, validate_url):
    from bs4 import BeautifulSoup
    from open_webui.retrieval.web.utils import assert_identity_encoding, get_ssrf_safe_session
    from yarl import URL

    target = URL(url)
    async with get_ssrf_safe_session(trust_env=False, store_cookies=False) as session:
        for _ in range(6):
            if target.scheme not in ("http", "https") or target.user is not None or target.port not in (80, 443):
                raise ValueError("Expected a public HTTP(S) URL.")
            await asyncio.to_thread(validate_url, str(target))
            async with session.get(
                target, allow_redirects=False, auto_decompress=False, headers={"Accept-Encoding": "identity"},
            ) as response:
                if response.status in (301, 302, 303, 307, 308) and response.headers.get("Location"):
                    target = target.join(URL(response.headers["Location"]))
                    continue
                response.raise_for_status()
                if response.content_type not in ("text/html", "application/xhtml+xml", "text/plain"):
                    return {"error": "This URL does not serve an HTML or plain text page."}
                assert_identity_encoding(response.headers.getall("Content-Encoding", ()))
                try:
                    body = await response.content.readexactly(MAX_PAGE_BYTES + 1)
                except asyncio.IncompleteReadError as error:
                    body = error.partial
                page = body[:MAX_PAGE_BYTES].decode(response.charset or "utf-8", errors="replace")
                if response.content_type != "text/plain":
                    soup = BeautifulSoup(page, "lxml")
                    main = soup.find("main") or soup.find("article") or soup.body or soup
                    page = main.get_text(separator=" ", strip=True)
                return {
                    "url": str(response.url),
                    "text": page[:MAX_PAGE_CHARS],
                    "truncated": len(body) > MAX_PAGE_BYTES or len(page) > MAX_PAGE_CHARS,
                }
    return {"error": "The URL redirected too many times."}
