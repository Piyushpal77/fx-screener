export function readParams() {
  return new URLSearchParams(window.location.search);
}

export function navigateUrl(
  params: Record<string, string | number | null | undefined>,
  replace = false,
) {
  const next = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v != null && v !== "") next.set(k, String(v));
  }
  const query = next.toString();
  const target = query ? "?" + query : window.location.pathname;
  if (replace) {
    window.history.replaceState(null, "", target);
  } else {
    window.history.pushState(null, "", target);
    window.dispatchEvent(new PopStateEvent("popstate"));
  }
}

export function isPlainLeftClick(e: {
  button?: number;
  metaKey: boolean;
  ctrlKey: boolean;
  shiftKey: boolean;
  altKey: boolean;
}) {
  return (
    (e.button == null || e.button === 0) &&
    !e.metaKey &&
    !e.ctrlKey &&
    !e.shiftKey &&
    !e.altKey
  );
}
