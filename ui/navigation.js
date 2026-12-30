// Streamlit handles phone user agents natively. Cover narrow browsers and
// tablets only if navigation succeeded and the drawer is still open.
(() => {
  if (window.tunesmithNavigation) return;
  window.tunesmithNavigation = true;
  const narrow = matchMedia("(max-width: 768px)");
  const heading = () => document.querySelector('[data-testid="stMain"] h1');
  let generation = 0;
  function follow(path) {
    if (!narrow.matches) return;
    const id = ++generation;
    const previous = heading()?.textContent;
    const deadline = performance.now() + 8000;
    function check() {
      if (id !== generation || !narrow.matches || performance.now() > deadline) return;
      const title = heading();
      if (location.pathname !== path || !title || title.textContent === previous) {
        setTimeout(check, 80);
        return;
      }
      const sidebar = document.querySelector('[data-testid="stSidebar"][aria-expanded="true"]');
      sidebar?.querySelector('[data-testid="stSidebarCollapseButton"] button')?.click();
      title.tabIndex = -1;
      title.focus({preventScroll: true});
    }
    requestAnimationFrame(check);
  }
  document.addEventListener("click", event => {
    if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest('a[data-testid="stSidebarNavLink"]');
    if (link && link.pathname !== location.pathname) follow(link.pathname);
  }, true);
  window.addEventListener("popstate", () => follow(location.pathname));
})();
