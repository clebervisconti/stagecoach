export default function AppLoading() {
  return (
    <div className="grid gap-4 px-6 py-8" aria-busy="true">
      <p className="sr-only">Loading</p>
      <div className="k-skel" style={{ height: 36, width: "42%" }} />
      <div className="k-skel" style={{ height: 16, width: "68%" }} />
      <div className="cs-panel" aria-hidden="true">
        <div className="k-skel" style={{ height: 18, width: "28%" }} />
        <div className="k-skel" style={{ height: 72 }} />
      </div>
    </div>
  );
}
