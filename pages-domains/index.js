// Gives Cloudflare Pages projects a thite.site address: <name>.thite.site serves <name>.pages.dev.
// Add a host by adding a route in wrangler.jsonc; the subdomain must match the Pages project name.
export default {
  async fetch(request) {
    const url = new URL(request.url);
    const publicHost = url.hostname;
    const pagesHost = `${publicHost.split('.')[0]}.pages.dev`;
    url.hostname = pagesHost;
    const res = await fetch(new Request(url, request), { redirect: 'manual' });

    // Keep redirects on the thite.site address.
    const location = res.headers.get('Location');
    if (!location) return res;
    const target = new URL(location, url);
    if (target.hostname !== pagesHost) return res;
    target.hostname = publicHost;
    const out = new Response(res.body, res);
    out.headers.set('Location', target.href);
    return out;
  },
};
