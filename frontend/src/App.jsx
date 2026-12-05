import { useEffect, useMemo, useState } from "react";

const API_BASE =
  import.meta.env.VITE_API_BASE ||
  `http://${window.location.hostname || "127.0.0.1"}:8000`;

function formatTs(val) {
  if (!val) return "-";
  const d = new Date(val);
  if (Number.isNaN(d.getTime())) return String(val);
  return d.toLocaleString();
}

function getVehicleType(ev) {
  return ev?.vehicle_type || ev?.type || ev?.class_name || ev?.label || "vehicle";
}

function getColor(ev) {
  return ev?.color || ev?.vehicle_color || "unknown";
}

function getDirection(ev) {
  return String(ev?.direction || ev?.dir || "").toUpperCase();
}

function isChallan(ev) {
  const raw = ev?.challan ?? ev?.is_challan ?? ev?.violation ?? false;
  if (typeof raw === "boolean") return raw;
  return ["true", "1", "yes", "challan"].includes(String(raw).toLowerCase());
}

export default function App() {
  const [summary, setSummary] = useState({
    total_events: 0,
    total_in: 0,
    total_out: 0,
    total_challans: 0,
    by_type: [],
    by_color: [],
  });
  const [sources, setSources] = useState([]);
  const [events, setEvents] = useState([]);

  const [selectedSource, setSelectedSource] = useState("ALL");
  const [selectedDate, setSelectedDate] = useState("");
  const [directionFilter, setDirectionFilter] = useState("ALL");
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [colorFilter, setColorFilter] = useState("ALL");
  const [limit, setLimit] = useState(25);

  const [autoRefresh, setAutoRefresh] = useState(true);
  const [liveVideo, setLiveVideo] = useState(true);
  const [streamTick, setStreamTick] = useState(0);
  const [lastUpdated, setLastUpdated] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [isMobile, setIsMobile] = useState(
    typeof window !== "undefined" ? window.innerWidth <= 820 : false
  );

  useEffect(() => {
    const handleResize = () => setIsMobile(window.innerWidth <= 820);
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  useEffect(() => {
    if (!liveVideo) return;
    const timer = setInterval(() => {
      setStreamTick((prev) => prev + 1);
    }, 350);
    return () => clearInterval(timer);
  }, [liveVideo]);

  const queryString = useMemo(() => {
    const params = new URLSearchParams();
    if (selectedSource && selectedSource !== "ALL") {
      params.set("source_label", selectedSource);
    }
    if (selectedDate) {
      params.set("date", selectedDate);
    }
    if (directionFilter && directionFilter !== "ALL") {
      params.set("direction", directionFilter);
    }
    if (typeFilter && typeFilter !== "ALL") {
      params.set("vehicle_type", typeFilter);
    }
    return params.toString();
  }, [selectedSource, selectedDate, directionFilter, typeFilter]);

  async function fetchDashboardData(showSpinner = false) {
    if (showSpinner) setLoading(true);
    try {
      const qs = queryString ? `&${queryString}` : "";
      const [sumRes, evRes, srcRes] = await Promise.all([
        fetch(`${API_BASE}/api/summary?${queryString}`),
        fetch(`${API_BASE}/api/events?limit=${limit}${qs}`),
        fetch(`${API_BASE}/api/sources`),
      ]);

      if (!sumRes.ok) {
        throw new Error(`Summary API failed (${sumRes.status})`);
      }
      if (!evRes.ok) {
        throw new Error(`Events API failed (${evRes.status})`);
      }

      const sumData = await sumRes.json();
      const evData = await evRes.json();
      const srcData = srcRes.ok ? await srcRes.json() : { sources: [] };

      setSummary({
        total_events: Number(sumData?.total_events ?? 0),
        total_in: Number(sumData?.total_in ?? 0),
        total_out: Number(sumData?.total_out ?? 0),
        total_challans: Number(sumData?.total_challans ?? 0),
        by_type: Array.isArray(sumData?.by_type) ? sumData.by_type : [],
        by_color: Array.isArray(sumData?.by_color) ? sumData.by_color : [],
      });

      const list = Array.isArray(evData?.events)
        ? evData.events
        : Array.isArray(evData)
        ? evData
        : [];
      setEvents(list);

      if (Array.isArray(srcData?.sources)) {
        setSources(srcData.sources);
      }

      setLastUpdated(new Date().toLocaleTimeString());
      setErrorMsg("");
    } catch (err) {
      setErrorMsg(err?.message || "Failed to sync dashboard data");
    } finally {
      if (showSpinner) setLoading(false);
    }
  }

  useEffect(() => {
    fetchDashboardData(true);
  }, [queryString, limit]);

  useEffect(() => {
    if (!autoRefresh) return;
    const interval = setInterval(() => {
      fetchDashboardData(false);
    }, 3000);
    return () => clearInterval(interval);
  }, [autoRefresh, queryString, limit]);

  const filteredEvents = useMemo(() => {
    if (!colorFilter || colorFilter === "ALL") return events;
    return events.filter(
      (ev) => getColor(ev).toLowerCase() === colorFilter.toLowerCase()
    );
  }, [events, colorFilter]);

  const typeOptions = useMemo(() => {
    const names = new Set(["car", "motorcycle", "bus", "truck"]);
    for (const item of summary.by_type) {
      if (item?.name) names.add(String(item.name));
    }
    return Array.from(names);
  }, [summary.by_type]);

  const colorOptions = useMemo(() => {
    const names = new Set();
    for (const item of summary.by_color) {
      if (item?.name) names.add(String(item.name));
    }
    for (const ev of events) {
      const c = getColor(ev);
      if (c && c !== "unknown") names.add(c);
    }
    return Array.from(names);
  }, [summary.by_color, events]);

  const maxTypeCount = useMemo(() => {
    const vals = summary.by_type.map((x) => Number(x?.count || 0));
    return Math.max(1, ...vals);
  }, [summary.by_type]);

  const maxColorCount = useMemo(() => {
    const vals = summary.by_color.map((x) => Number(x?.count || 0));
    return Math.max(1, ...vals);
  }, [summary.by_color]);

  const streamUrl = `${API_BASE}/api/stream?v=${streamTick}`;

  const s = {
    page: {
      minHeight: "100vh",
      background: "#090d14",
      color: "#eef2f7",
      fontFamily: "Inter, system-ui, -apple-system, sans-serif",
      padding: isMobile ? "10px" : "16px 20px",
      boxSizing: "border-box",
    },
    container: {
      maxWidth: "1360px",
      margin: "0 auto",
      display: "flex",
      flexDirection: "column",
      gap: "12px",
    },
    header: {
      display: "flex",
      flexWrap: "wrap",
      justifyContent: "space-between",
      alignItems: "center",
      gap: "10px",
      background: "#101722",
      border: "1px solid #1e293b",
      borderRadius: "10px",
      padding: "12px 14px",
    },
    title: {
      margin: 0,
      fontSize: isMobile ? "17px" : "20px",
      fontWeight: 700,
    },
    subtitle: {
      margin: "2px 0 0",
      fontSize: "12px",
      color: "#94a3b8",
    },
    controlsRow: {
      display: "flex",
      flexWrap: "wrap",
      alignItems: "center",
      gap: "8px",
    },
    badgeTime: {
      fontSize: "11px",
      color: "#cbd5e1",
      background: "#172030",
      border: "1px solid #263349",
      padding: "6px 10px",
      borderRadius: "7px",
    },
    btn: (active = false, activeBg = "#16a34a") => ({
      border: "1px solid #334155",
      background: active ? activeBg : "#182232",
      color: "#f8fafc",
      padding: "6px 11px",
      borderRadius: "7px",
      fontSize: "12px",
      fontWeight: 600,
      cursor: "pointer",
    }),
    topGrid: {
      display: "grid",
      gridTemplateColumns: isMobile ? "1fr" : "1.55fr 1fr",
      gap: "12px",
      alignItems: "stretch",
    },
    card: {
      background: "#101722",
      border: "1px solid #1e293b",
      borderRadius: "10px",
      padding: "12px 14px",
    },
    cardHeader: {
      display: "flex",
      justifyContent: "space-between",
      alignItems: "center",
      gap: "8px",
      marginBottom: "10px",
    },
    cardTitle: {
      margin: 0,
      fontSize: "14px",
      fontWeight: 600,
    },
    videoBox: {
      width: "100%",
      aspectRatio: "16 / 9",
      background: "#070a10",
      borderRadius: "8px",
      overflow: "hidden",
      border: "1px solid #1e293b",
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
    },
    videoImg: {
      width: "100%",
      height: "100%",
      objectFit: "contain",
      display: "block",
    },
    videoPlaceholder: {
      color: "#94a3b8",
      fontSize: "13px",
      padding: "16px",
      textAlign: "center",
    },
    kpiStack: {
      display: "grid",
      gridTemplateColumns: isMobile ? "repeat(2, 1fr)" : "1fr",
      gap: "10px",
      height: "100%",
    },
    kpiCard: {
      background: "#101722",
      border: "1px solid #1e293b",
      borderRadius: "10px",
      padding: "12px 14px",
      display: "flex",
      flexDirection: "column",
      justifyContent: "center",
      alignItems: "center",
      textAlign: "center",
    },
    kpiLabel: {
      fontSize: "12px",
      color: "#94a3b8",
      marginBottom: "4px",
    },
    kpiVal: (color = "#f8fafc") => ({
      fontSize: isMobile ? "22px" : "26px",
      fontWeight: 700,
      color,
      lineHeight: 1.15,
    }),
    twoCol: {
      display: "grid",
      gridTemplateColumns: isMobile ? "1fr" : "1fr 1fr",
      gap: "12px",
    },
    barRow: {
      marginBottom: "10px",
    },
    barTop: {
      display: "flex",
      justifyContent: "space-between",
      fontSize: "12px",
      marginBottom: "4px",
    },
    barTrack: {
      width: "100%",
      height: "7px",
      background: "#1c2638",
      borderRadius: "999px",
      overflow: "hidden",
    },
    barFill: (pct, color) => ({
      width: `${Math.min(100, Math.max(2, pct))}%`,
      height: "100%",
      background: color,
      borderRadius: "999px",
      transition: "width 0.25s ease",
    }),
    filterBar: {
      display: "flex",
      flexWrap: "wrap",
      gap: "8px",
      alignItems: "center",
    },
    select: {
      background: "#172030",
      color: "#f1f5f9",
      border: "1px solid #334155",
      borderRadius: "7px",
      padding: "6px 9px",
      fontSize: "12px",
    },
    tableWrap: {
      width: "100%",
      overflowX: "auto",
      marginTop: "10px",
    },
    table: {
      width: "100%",
      borderCollapse: "collapse",
      fontSize: "12px",
    },
    th: {
      textAlign: "left",
      padding: "8px 10px",
      color: "#94a3b8",
      borderBottom: "1px solid #243044",
      whiteSpace: "nowrap",
    },
    td: {
      padding: "8px 10px",
      borderBottom: "1px solid #172030",
      whiteSpace: "nowrap",
    },
    errBox: {
      background: "#3b0d14",
      border: "1px solid #991b1b",
      color: "#fecaca",
      padding: "8px 12px",
      borderRadius: "8px",
      fontSize: "12px",
    },
  };

  return (
    <div style={s.page}>
      <div style={s.container}>
        <header style={s.header}>
          <div>
            <h1 style={s.title}>Vehicle Analytics & Live Vision Dashboard</h1>
            <p style={s.subtitle}>
              YOLOv8 + OpenCV + PostgreSQL + FastAPI Telemetry
            </p>
          </div>

          <div style={s.controlsRow}>
            <span style={s.badgeTime}>
              Updated: {lastUpdated || "-"}
            </span>
            <button
              type="button"
              style={s.btn(liveVideo, "#2563eb")}
              onClick={() => {
                setLiveVideo((prev) => !prev);
                setStreamTick((n) => n + 1);
              }}
            >
              Live Video: {liveVideo ? "ON" : "OFF"}
            </button>
            <button
              type="button"
              style={s.btn(autoRefresh, "#16a34a")}
              onClick={() => setAutoRefresh((prev) => !prev)}
            >
              Auto-Refresh: {autoRefresh ? "ON" : "OFF"}
            </button>
            <button
              type="button"
              style={s.btn(false)}
              onClick={() => fetchDashboardData(true)}
            >
              {loading ? "Syncing..." : "Refresh"}
            </button>
          </div>
        </header>

        {errorMsg ? <div style={s.errBox}>{errorMsg}</div> : null}

        <section style={s.topGrid}>
          <div style={s.card}>
            <div style={s.cardHeader}>
              <h2 style={s.cardTitle}>Live OpenCV Vision Stream</h2>
              <button
                type="button"
                style={s.btn(false)}
                onClick={() => {
                  setLiveVideo(true);
                  setStreamTick((n) => n + 1);
                }}
              >
                Reload Stream
              </button>
            </div>
            <div style={s.videoBox}>
              {liveVideo ? (
                <img
                  src={streamUrl}
                  alt="Live OpenCV Vision Stream"
                  style={s.videoImg}
                  onError={() => {}}
                />
              ) : (
                <div style={s.videoPlaceholder}>
                  Live stream paused or unavailable
                </div>
              )}
            </div>
          </div>

          <div style={s.kpiStack}>
            <div style={s.kpiCard}>
              <div style={s.kpiLabel}>Total Events</div>
              <div style={s.kpiVal("#f8fafc")}>{summary.total_events}</div>
            </div>
            <div style={s.kpiCard}>
              <div style={s.kpiLabel}>Total IN</div>
              <div style={s.kpiVal("#22c55e")}>{summary.total_in}</div>
            </div>
            <div style={s.kpiCard}>
              <div style={s.kpiLabel}>Total OUT</div>
              <div style={s.kpiVal("#38bdf8")}>{summary.total_out}</div>
            </div>
          </div>
        </section>

        <section style={s.twoCol}>
          <div style={s.card}>
            <div style={s.cardHeader}>
              <h2 style={s.cardTitle}>By Vehicle Type</h2>
            </div>
            {summary.by_type.length === 0 ? (
              <div style={s.videoPlaceholder}>No vehicle type data</div>
            ) : (
              summary.by_type.map((item) => {
                const count = Number(item?.count || 0);
                const pct = (count / maxTypeCount) * 100;
                return (
                  <div key={item.name} style={s.barRow}>
                    <div style={s.barTop}>
                      <span>{item.name}</span>
                      <strong>{count}</strong>
                    </div>
                    <div style={s.barTrack}>
                      <div style={s.barFill(pct, "#3b82f6")} />
                    </div>
                  </div>
                );
              })
            )}
          </div>

          <div style={s.card}>
            <div style={s.cardHeader}>
              <h2 style={s.cardTitle}>By Detected Color</h2>
            </div>
            {summary.by_color.length === 0 ? (
              <div style={s.videoPlaceholder}>No color data</div>
            ) : (
              summary.by_color.map((item) => {
                const count = Number(item?.count || 0);
                const pct = (count / maxColorCount) * 100;
                return (
                  <div key={item.name} style={s.barRow}>
                    <div style={s.barTop}>
                      <span>{item.name}</span>
                      <strong>{count}</strong>
                    </div>
                    <div style={s.barTrack}>
                      <div style={s.barFill(pct, "#f59e0b")} />
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </section>

        <section style={s.card}>
          <div style={s.cardHeader}>
            <h2 style={s.cardTitle}>Recent Vehicle Events</h2>
            <div style={s.filterBar}>
              {sources.length > 0 ? (
                <select
                  style={s.select}
                  value={selectedSource}
                  onChange={(e) => setSelectedSource(e.target.value)}
                >
                  <option value="ALL">All Sources</option>
                  {sources.map((src) => (
                    <option key={src.source_label} value={src.source_label}>
                      {src.source_label}
                    </option>
                  ))}
                </select>
              ) : null}

              <input
                type="date"
                style={s.select}
                value={selectedDate}
                onChange={(e) => setSelectedDate(e.target.value)}
              />

              <select
                style={s.select}
                value={directionFilter}
                onChange={(e) => setDirectionFilter(e.target.value)}
              >
                <option value="ALL">All Directions</option>
                <option value="IN">IN</option>
                <option value="OUT">OUT</option>
              </select>

              <select
                style={s.select}
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
              >
                <option value="ALL">All Types</option>
                {typeOptions.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>

              <select
                style={s.select}
                value={colorFilter}
                onChange={(e) => setColorFilter(e.target.value)}
              >
                <option value="ALL">All Colors</option>
                {colorOptions.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>

              <select
                style={s.select}
                value={limit}
                onChange={(e) => setLimit(Number(e.target.value))}
              >
                <option value={25}>25</option>
                <option value={50}>50</option>
                <option value={100}>100</option>
              </select>
            </div>
          </div>

          <div style={s.tableWrap}>
            <table style={s.table}>
              <thead>
                <tr>
                  <th style={s.th}>ID</th>
                  <th style={s.th}>VEHICLE_ID</th>
                  <th style={s.th}>VEHICLE_TYPE</th>
                  <th style={s.th}>COLOR</th>
                  <th style={s.th}>DIRECTION</th>
                  <th style={s.th}>TIMESTAMP</th>
                  <th style={s.th}>SOURCE_LABEL</th>
                  <th style={s.th}>CHALLAN</th>
                </tr>
              </thead>
              <tbody>
                {filteredEvents.length === 0 ? (
                  <tr>
                    <td style={s.td} colSpan={8}>
                      No vehicle events found for the selected filters.
                    </td>
                  </tr>
                ) : (
                  filteredEvents.map((ev, idx) => (
                    <tr key={ev.id ?? `${ev.vehicle_id || "ev"}-${idx}`}>
                      <td style={s.td}>{ev.id ?? idx + 1}</td>
                      <td style={s.td}>{ev.vehicle_id ?? "-"}</td>
                      <td style={s.td}>{getVehicleType(ev)}</td>
                      <td style={s.td}>{getColor(ev)}</td>
                      <td style={s.td}>{getDirection(ev) || "-"}</td>
                      <td style={s.td}>{formatTs(ev.timestamp || ev.created_at)}</td>
                      <td style={s.td}>{ev.source_label || "-"}</td>
                      <td style={s.td}>{isChallan(ev) ? "Yes" : "No"}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}