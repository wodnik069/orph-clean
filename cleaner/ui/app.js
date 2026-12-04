/* Orph Clean — Apple-inspired Frontend Controller */
(() => {
  "use strict";

  // SF Symbols–inspired crisp inline SVG icons (1.65px rounded stroke)
  const ICONS = {
    sparkles: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z"/><path d="M19 3l.7 1.8L21.5 5.5l-1.8.7L19 8l-.7-1.8-1.8-.7 1.8-.7L19 3z"/></svg>`,
    layers: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 3 21 8 12 13 3 8 12 3"/><polyline points="3 12.5 12 17.5 21 12.5"/><polyline points="3 17 12 22 21 17"/></svg>`,
    search: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><line x1="20" y1="20" x2="16.2" y2="16.2"/></svg>`,
    shield: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v5c0 4.8-3 8.6-7 10-4-1.4-7-5.2-7-10V6l7-3z"/></svg>`,
    clock: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><polyline points="12 7.5 12 12 15 14"/></svg>`,
    sliders: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><line x1="4" y1="7" x2="20" y2="7"/><line x1="4" y1="17" x2="20" y2="17"/><circle cx="9" cy="7" r="2.2" fill="var(--bg-sidebar)"/><circle cx="15" cy="17" r="2.2" fill="var(--bg-sidebar)"/></svg>`,
    lock: `<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7a4 4 0 018 0v4"/></svg>`,
    unlock: `<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7a4 4 0 017.4-2"/></svg>`,
    refresh: `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11a8 8 0 10-2.3 5.6"/><polyline points="20 4 20 11 13 11"/></svg>`,
    stop: `<svg viewBox="0 0 24 24" width="13" height="13" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2.5"/></svg>`,
    trash: `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M8 6V4.5A1.5 1.5 0 019.5 3h5A1.5 1.5 0 0116 4.5V6"/><path d="M18.5 6l-.8 13a2 2 0 01-2 1.9H8.3a2 2 0 01-2-1.9L5.5 6"/></svg>`,
    share: `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 15V4"/><polyline points="7.5 8.5 12 4 16.5 8.5"/><path d="M5 13v5a2 2 0 002 2h10a2 2 0 002-2v-5"/></svg>`,
    folder: `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V7z"/></svg>`,
    drive: `<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="6" width="18" height="12" rx="3"/><line x1="3" y1="13.5" x2="21" y2="13.5"/><circle cx="17" cy="15.7" r="0.8" fill="currentColor"/></svg>`,
    copy: `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/></svg>`,
    eyeOff: `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M17.9 17.9A10 10 0 0112 20c-6 0-9.5-8-9.5-8a18.5 18.5 0 014.1-5.5"/><path d="M9.9 4.2A9.8 9.8 0 0112 4c6 0 9.5 8 9.5 8a18.5 18.5 0 01-2.2 3.4"/><line x1="2" y1="2" x2="22" y2="22"/></svg>`,
    sun: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2.5 12h2M19.5 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>`,
    moon: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M20.5 14.5A8.5 8.5 0 119.5 3.5a6.8 6.8 0 0011 11z"/></svg>`,
    sidebarRight: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><line x1="15.5" y1="4" x2="15.5" y2="20"/></svg>`,
    alert: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.3 4.2L2.7 17.5A2 2 0 004.4 20.5h15.2a2 2 0 001.7-3L13.7 4.2a2 2 0 00-3.4 0z"/><line x1="12" y1="9.5" x2="12" y2="13.5"/><circle cx="12" cy="16.8" r="0.7" fill="currentColor"/></svg>`,
    info: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="12" y1="11" x2="12" y2="16"/><circle cx="12" cy="8" r="0.7" fill="currentColor"/></svg>`,
    checkCircle: `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9.5"/><polyline points="8.2 12.2 10.9 14.9 16 9.5"/></svg>`,
    gamepad: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2.5" y="7" width="19" height="10" rx="5"/><path d="M7.5 10v4M5.5 12h4"/><circle cx="15.5" cy="11" r="0.8" fill="currentColor"/><circle cx="17.5" cy="13" r="0.8" fill="currentColor"/></svg>`,
    cpu: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2.5v3.5M15 2.5v3.5M9 18v3.5M15 18v3.5M2.5 9H6M2.5 15H6M18 9h3.5M18 15h3.5"/></svg>`,
    puzzle: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 13.5v4a2 2 0 01-2 2h-4a2 2 0 010-4h-3a2 2 0 010 4h-4a2 2 0 01-2-2v-4a2 2 0 004 0v-3a2 2 0 00-4 0v-4a2 2 0 012-2h11a2 2 0 012 2v4a2 2 0 01-4 0"/></svg>`,
    download: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11"/><polyline points="7.5 10.5 12 15 16.5 10.5"/><path d="M5 19h14"/></svg>`,
    globe: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3.5 9h17M3.5 15h17M12 3a13 13 0 010 18M12 3a13 13 0 000 18"/></svg>`,
    save: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4h11l3 3v12a1.5 1.5 0 01-1.5 1.5h-11A1.5 1.5 0 015 19V4z"/><rect x="8.5" y="4" width="6" height="4.5"/><rect x="8" y="13.5" width="8" height="7"/></svg>`,
    bug: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="8" width="8" height="10" rx="4"/><path d="M9 8V6a3 3 0 016 0v2M4 11h4M16 11h4M4 15h4M16 15h4M6 6l2.5 2M18 6l-2.5 2"/></svg>`,
    user: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.8"/><path d="M5 20a7 7 0 0114 0"/></svg>`,
    box: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/></svg>`,
    key: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="12" r="4"/><path d="M12 12h9M17 12v3M20 12v2"/></svg>`,
    grid: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.8"/></svg>`,
    shieldAlert: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v5c0 4.8-3 8.6-7 10-4-1.4-7-5.2-7-10V6l7-3z"/><line x1="12" y1="8.5" x2="12" y2="12.5"/><circle cx="12" cy="15.8" r="0.7" fill="currentColor"/></svg>`,
    chevronRight: `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 6 15 12 9 18"/></svg>`,
  };

  const CATEGORY_META = {
    common_orphan:       { icon: "gamepad",  label: "Остатки игр",     color: "#FF453A", desc: "Папки в steamapps/common от уже удалённых из Steam игр." },
    shadercache_orphan:  { icon: "sparkles", label: "Шейдеры Steam",   color: "#FF9F0A", desc: "Скомпилированные шейдеры и compatdata удалённых игр." },
    workshop_orphan:     { icon: "puzzle",   label: "Мастерская",      color: "#BF5AF2", desc: "Файлы и манифесты Steam Workshop от удалённых игр." },
    downloading_temp:    { icon: "download", label: "Загрузки и Temp", color: "#E6A800", desc: "Зависшие незавершённые загрузки и старые временные файлы." },
    steam_cache:         { icon: "globe",    label: "Кэш Steam",       color: "#0A84FF", desc: "Кэш встроенного браузера (htmlcache), httpcache, дампы и логи Steam." },
    userdata_orphan:     { icon: "save",     label: "Userdata (сейвы)",color: "#30D158", desc: "Локальные сохранения, скриншоты и конфиги — проверьте перед удалением." },
    crash_dumps:         { icon: "bug",      label: "Дампы сбоев",     color: "#FF375F", desc: "Файлы дампов аварийного завершения программ Windows (.dmp)." },
    gpu_cache:           { icon: "cpu",      label: "Кэш GPU",         color: "#32ADE6", desc: "Общий кэш шейдеров драйвера NVIDIA/AMD/Intel/D3D (пересоздаётся сам)." },
    profile_leftover:    { icon: "user",     label: "Профиль Windows", color: "#5E5CE6", desc: "Папки удалённых игр в Documents, Saved Games и AppData (проверьте сейвы!)." },
    programdata_leftover:{ icon: "box",         label: "ProgramData",     color: "#AC8E68", desc: "Остаточные каталоги игр и лаунчеров в ProgramData." },
    launcher_leftover:   { icon: "grid",        label: "Лаунчеры",        color: "#00C7BE", desc: "Кэши и остатки Epic Games, EA App / Origin, Ubisoft Connect и GOG Galaxy." },
    anticheat_leftover:  { icon: "shieldAlert", label: "Античиты",        color: "#DA62C4", desc: "Остаточные службы, кэши и модули EasyAntiCheat, BattlEye и EA AntiCheat." },
    registry_orphan:     { icon: "key",         label: "Реестр Windows",  color: "#8E8E93", desc: "Остаточные записи удаления Steam App в реестре Windows." },
  };

  const CONF_LABEL = {
    high: "Безопасно",
    medium: "Проверить",
    low: "Кэш",
  };

  const state = {
    view: "overview",         // 'overview' | 'all' | 'games' | 'cat:<key>' | 'search' | 'exclusions' | 'history'
    confFilter: "all",        // 'all' | 'high' | 'medium' | 'low'
    gamesFilter: "all",       // 'all' | 'sized' | 'multi' | 'regonly'
    gamesSort: "size_desc",   // 'size_desc' | 'count_desc' | 'name_asc'
    expandedGames: new Set(),
    filterText: "",
    sortKey: "size",
    sortDir: "desc",
    busy: false,
    busyMode: null,           // 'scan' | 'delete' | 'search'
    hasScanned: false,
    rawFindings: [],
    findings: [],
    hiddenThirdPartyDumps: 0,
    hiddenThirdPartyDumpBytes: 0,
    selectedPaths: new Set(), // normalized lowercase paths
    focusedPath: null,
    inspectorOpen: false,
    searchResults: [],
    searchSelected: new Set(),
    searchQuery: "",
    libraries: [],
    uninstalledGames: [],
    excludedSkipped: 0,
    isAdmin: false,
    steamRunning: false,
    systemDark: true,
    detectedSteam: "",
    dataDir: "",
    version: "1.0.0",
    settings: {
      theme: "system",
      accent: "blue",
      steam_path: "",
      include_userdata: true,
      include_crashdumps: true,
      steam_crashdumps_only: false,
      include_gpu_cache: true,
      include_steam_cache: true,
      include_profile: true,
      include_launchers: true,
      include_anticheats: true,
      include_registry: true,
      auto_scan: true,
      backup_registry: true,
      exclusions: [],
    },
    history: {
      entries: [],
      total_freed_bytes: 0,
      total_deleted: 0,
      total_errors: 0,
    },
    permanentDelete: false,
    sheetKeyHandler: null,
    findingsByPath: new Map(),
    searchByPath: new Map(),
    categoryStatsCache: null,
    gameGroupsCache: null,
    sidebarSignature: "",
    filterTimer: 0,
  };

  function applyGlobalFilters() {
    const onlySteamDumps = !!state.settings.steam_crashdumps_only;
    let hiddenCnt = 0;
    let hiddenBytes = 0;
    if (onlySteamDumps) {
      state.findings = state.rawFindings.filter((f) => {
        if (f.category_key === "crash_dumps" && f.is_steam_related === false) {
          hiddenCnt += 1;
          hiddenBytes += f.size_bytes;
          state.selectedPaths.delete(normPath(f.path));
          return false;
        }
        return true;
      });
    } else {
      state.findings = [...state.rawFindings];
    }
    state.hiddenThirdPartyDumps = hiddenCnt;
    state.hiddenThirdPartyDumpBytes = hiddenBytes;
    rebuildFindingsIndex();
    if (state.focusedPath && !state.findingsByPath.has(state.focusedPath)) {
      state.focusedPath = null;
    }
  }

  function rebuildFindingsIndex() {
    state.findingsByPath = new Map(state.findings.map((f) => [normPath(f.path), f]));
    state.categoryStatsCache = null;
    state.gameGroupsCache = null;
  }

  function makeInitials(name) {
    const cleaned = String(name || "")
      .replace(/[™®©:–—\-_/\\().,!?]/g, " ")
      .trim();
    const parts = cleaned.split(/\s+/).filter(Boolean);
    if (parts.length === 0) return "?";
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }

  function titleQuality(f, cand) {
    const low = cand.toLowerCase();
    const notPlaceholder = low.startsWith("steam app ") || low.startsWith("appid ") ? 0 : 1;
    const hasAppId = f.app_id ? 1 : 0;
    const hasSpaces = cand.includes(" ") ? 1 : 0;
    return notPlaceholder * 10000 + hasAppId * 1000 + hasSpaces * 100 + Math.min(99, cand.length);
  }

  function computeGameGroups() {
    if (state.gameGroupsCache !== null) return state.gameGroupsCache;

    const appIdToKey = new Map();
    for (const f of state.findings) {
      if (f.app_id && f.group_key && f.group_key.startsWith("game:")) {
        if (!appIdToKey.has(f.app_id)) appIdToKey.set(f.app_id, f.group_key);
      }
    }

    const gamesMap = new Map();
    const sysMap = new Map();

    for (const f of state.findings) {
      let gkey = f.group_key || null;
      if (gkey && gkey.startsWith("app:") && f.app_id && appIdToKey.has(f.app_id)) {
        gkey = appIdToKey.get(f.app_id);
      }

      if (!gkey) {
        const skey = `sys:${f.category_key}`;
        let grp = sysMap.get(skey);
        if (!grp) {
          const meta = CATEGORY_META[f.category_key] || { label: f.category_short, color: "#8E8E93", icon: "folder" };
          grp = {
            key: skey,
            name: meta.label,
            icon: meta.icon,
            color: meta.color,
            isSystem: true,
            appId: null,
            items: [],
            totalBytes: 0,
            hasSaves: false,
            hasAdmin: false,
            allRegistry: false,
            catTotals: new Map(),
          };
          sysMap.set(skey, grp);
        }
        grp.items.push(f);
        grp.totalBytes += f.size_bytes;
        grp.catTotals.set(f.category_key, (grp.catTotals.get(f.category_key) || 0) + f.size_bytes);
        continue;
      }

      const cand = String(f.game_name || f.title || "").trim();
      const score = titleQuality(f, cand);
      let grp = gamesMap.get(gkey);
      if (!grp) {
        grp = {
          key: gkey,
          name: cand,
          _score: score,
          isSystem: false,
          appId: f.app_id || null,
          items: [],
          totalBytes: 0,
          hasSaves: false,
          hasAdmin: false,
          allRegistry: true,
          catTotals: new Map(),
        };
        gamesMap.set(gkey, grp);
      } else {
        if (score > grp._score) {
          grp.name = cand;
          grp._score = score;
        }
        if (!grp.appId && f.app_id) grp.appId = f.app_id;
      }
      grp.items.push(f);
      grp.totalBytes += f.size_bytes;
      if (f.category_key === "userdata_orphan" || f.category_key === "profile_leftover") {
        grp.hasSaves = true;
      }
      if (f.requires_admin && !state.isAdmin) grp.hasAdmin = true;
      if (!f.is_registry) grp.allRegistry = false;
      grp.catTotals.set(f.category_key, (grp.catTotals.get(f.category_key) || 0) + f.size_bytes);
    }

    const finalize = (grp) => {
      grp.items.sort((a, b) => (b.size_bytes - a.size_bytes) || (a.is_registry - b.is_registry));
      const cats = Array.from(grp.catTotals.entries())
        .map(([ck, bytes]) => {
          const meta = CATEGORY_META[ck] || { label: ck, color: "#8E8E93", icon: "folder" };
          return { key: ck, label: meta.label, color: meta.color, bytes };
        })
        .sort((a, b) => b.bytes - a.bytes);
      grp.categories = cats;
      if (!grp.isSystem) {
        const primary = cats.find((c) => c.key !== "registry_orphan") || cats[0];
        grp.color = primary ? primary.color : "#8E8E93";
      }
      return grp;
    };

    const games = Array.from(gamesMap.values()).map(finalize);
    const systems = Array.from(sysMap.values())
      .map(finalize)
      .sort((a, b) => b.totalBytes - a.totalBytes || b.items.length - a.items.length);

    state.gameGroupsCache = { games, systems };
    return state.gameGroupsCache;
  }

  function getVisibleGameGroups() {
    const { games, systems } = computeGameGroups();
    const q = state.filterText.trim().toLowerCase();

    const matchQuery = (grp) => {
      if (!q) return true;
      if (grp.name.toLowerCase().includes(q)) return true;
      if (grp.appId && grp.appId.includes(q)) return true;
      return grp.items.some(
        (f) => f.path.toLowerCase().includes(q) || f.category_short.toLowerCase().includes(q)
      );
    };

    let filteredGames = games.filter(matchQuery);
    if (state.gamesFilter === "sized") {
      filteredGames = filteredGames.filter((g) => g.totalBytes > 0);
    } else if (state.gamesFilter === "multi") {
      filteredGames = filteredGames.filter((g) => g.items.length >= 2);
    } else if (state.gamesFilter === "regonly") {
      filteredGames = filteredGames.filter((g) => g.allRegistry);
    }

    filteredGames.sort((a, b) => {
      if (state.gamesSort === "count_desc") {
        return (b.items.length - a.items.length) || (b.totalBytes - a.totalBytes) || a.name.localeCompare(b.name, "ru");
      }
      if (state.gamesSort === "name_asc") {
        return a.name.localeCompare(b.name, "ru");
      }
      return (b.totalBytes - a.totalBytes) || (b.items.length - a.items.length) || a.name.localeCompare(b.name, "ru");
    });

    const filteredSystems =
      state.gamesFilter === "regonly" ? [] : systems.filter(matchQuery);

    return { games: filteredGames, systems: filteredSystems };
  }

  function rebuildSearchIndex() {
    state.searchByPath = new Map(state.searchResults.map((f) => [normPath(f.path), f]));
  }

  // Helpers
  const $ = (id) => document.getElementById(id);
  const normPath = (p) => String(p || "").toLowerCase();

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatBytes(bytes) {
    let v = Number(bytes || 0);
    if (v < 0 || !Number.isFinite(v)) v = 0;
    const units = ["Б", "КБ", "МБ", "ГБ", "ТБ"];
    for (const u of units) {
      if (v < 1024 || u === "ТБ") {
        return u === "Б" ? `${Math.round(v)} ${u}` : `${v.toFixed(2)} ${u}`;
      }
      v /= 1024;
    }
    return "0 Б";
  }

  function formatDate(ts) {
    if (!ts) return "—";
    try {
      const d = new Date(ts * 1000);
      return d.toLocaleString("ru-RU", {
        year: "numeric", month: "short", day: "numeric",
        hour: "2-digit", minute: "2-digit",
      });
    } catch {
      return "—";
    }
  }

  function pluralObjects(n) {
    const mod10 = n % 10;
    const mod100 = n % 100;
    if (mod10 === 1 && mod100 !== 11) return `${n} объект`;
    if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return `${n} объекта`;
    return `${n} объектов`;
  }

  function pluralGames(n) {
    const mod10 = n % 10;
    const mod100 = n % 100;
    if (mod10 === 1 && mod100 !== 11) return `${n} игра`;
    if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return `${n} игры`;
    return `${n} игр`;
  }

  function pluralLibs(n) {
    const mod10 = n % 10;
    const mod100 = n % 100;
    if (mod10 === 1 && mod100 !== 11) return `${n} библиотека`;
    if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return `${n} библиотеки`;
    return `${n} библиотек`;
  }

  function hydrateStaticIcons() {
    document.querySelectorAll("[data-icon]").forEach((el) => {
      const name = el.getAttribute("data-icon");
      if (ICONS[name]) el.innerHTML = ICONS[name];
    });
  }

  function showToast(text) {
    const stack = $("toastStack");
    const node = document.createElement("div");
    node.className = "toast";
    node.textContent = text;
    stack.appendChild(node);
    setTimeout(() => {
      node.style.opacity = "0";
      node.style.transform = "translateY(6px)";
      node.style.transition = "opacity 180ms, transform 180ms";
      setTimeout(() => node.remove(), 200);
    }, 2400);
  }

  function api() {
    return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
  }

  // Theme & Accent
  function resolvedTheme() {
    if (state.settings.theme === "dark") return "dark";
    if (state.settings.theme === "light") return "light";
    return state.systemDark ? "dark" : "light";
  }

  function applyAppearance(notifyNative = true) {
    const theme = resolvedTheme();
    const accent = state.settings.accent || "blue";
    document.documentElement.setAttribute("data-theme", theme);
    document.documentElement.setAttribute("data-accent", accent);
    $("themeToggleIcon").innerHTML = theme === "dark" ? ICONS.sun : ICONS.moon;
    $("themeToggleBtn").title = theme === "dark" ? "Переключить на светлую тему" : "Переключить на тёмную тему";

    // Sync settings sheet controls
    document.querySelectorAll("#themeSegment .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.themeVal === state.settings.theme);
    });
    document.querySelectorAll("#accentSwatches .swatch").forEach((s) => {
      s.classList.toggle("active", s.dataset.accentVal === accent);
    });

    if (notifyNative && api()) {
      api().sync_titlebar(theme).catch(() => {});
    }
  }

  async function persistSettings(patch) {
    Object.assign(state.settings, patch);
    applyAppearance(true);
    if (api()) {
      try {
        const saved = await api().update_settings(state.settings);
        if (saved) state.settings = saved;
      } catch (e) {
        console.error(e);
      }
    }
  }

  // Group findings by category (cached until findings change)
  function computeCategoryStats() {
    if (state.categoryStatsCache !== null) {
      return state.categoryStatsCache;
    }
    const map = new Map();
    for (const f of state.findings) {
      let g = map.get(f.category_key);
      if (!g) {
        const meta = CATEGORY_META[f.category_key] || {
          icon: "folder",
          label: f.category_short || f.category,
          color: f.category_color || "#8E8E93",
          desc: "",
        };
        g = {
          key: f.category_key,
          label: meta.label,
          icon: meta.icon,
          color: meta.color,
          desc: meta.desc,
          count: 0,
          size: 0,
          safeCount: 0,
        };
        map.set(f.category_key, g);
      }
      g.count += 1;
      g.size += f.size_bytes;
      if (f.selected_by_default) g.safeCount += 1;
    }
    state.categoryStatsCache = Array.from(map.values()).sort((a, b) => b.size - a.size || b.count - a.count);
    return state.categoryStatsCache;
  }

  function getVisibleFindings() {
    let list = state.findings;
    if (state.view.startsWith("cat:")) {
      const catKey = state.view.slice(4);
      list = list.filter((f) => f.category_key === catKey);
    }
    if (state.confFilter !== "all") {
      list = list.filter((f) => f.confidence === state.confFilter);
    }
    const q = state.filterText.trim().toLowerCase();
    if (q) {
      list = list.filter(
        (f) =>
          f.display_target.toLowerCase().includes(q) ||
          f.path.toLowerCase().includes(q) ||
          f.category_short.toLowerCase().includes(q) ||
          (f.app_id && f.app_id.includes(q))
      );
    }

    const confRank = { high: 0, medium: 1, low: 2 };
    const dir = state.sortDir === "asc" ? 1 : -1;
    return [...list].sort((a, b) => {
      switch (state.sortKey) {
        case "size":
          return (a.size_bytes - b.size_bytes) * dir || a.display_target.localeCompare(b.display_target);
        case "name":
          return a.display_target.localeCompare(b.display_target, "ru") * dir;
        case "category":
          return a.category_short.localeCompare(b.category_short, "ru") * dir || (b.size_bytes - a.size_bytes);
        case "confidence":
          return (confRank[a.confidence] - confRank[b.confidence]) * dir || (b.size_bytes - a.size_bytes);
        default:
          return 0;
      }
    });
  }

  // Rendering
  function renderEnvStatus() {
    const dot = $("steamStatusDot");
    const txt = $("steamStatusText");
    if (state.steamRunning) {
      dot.className = "status-dot warn";
      txt.textContent = "Steam запущен";
    } else {
      dot.className = "status-dot ok";
      txt.textContent = "Steam закрыт";
    }
    $("steamRunningBanner").classList.toggle("hidden", !state.steamRunning);

    const adminPill = $("adminStatusPill");
    const adminTxt = $("adminStatusText");
    const adminIcon = adminPill.querySelector(".env-pill-icon");
    if (state.isAdmin) {
      adminPill.classList.add("is-admin");
      adminPill.classList.remove("clickable");
      adminIcon.innerHTML = ICONS.unlock;
      adminTxt.textContent = "Администратор";
      adminPill.title = "Приложение запущено с правами администратора";
    } else {
      adminPill.classList.remove("is-admin");
      adminPill.classList.add("clickable");
      adminIcon.innerHTML = ICONS.lock;
      adminTxt.textContent = "Повысить права (UAC)";
      adminPill.title = "Нажмите, чтобы перезапустить от имени администратора (нужно для очистки реестра HKLM)";
    }
  }

  function renderSidebar() {
    $("badgeAll").textContent = String(state.findings.length);
    $("badgeGames").textContent = String(computeGameGroups().games.length);
    $("badgeExclusions").textContent = String(state.settings.exclusions.length);

    const catWrap = $("sidebarCategories");
    const stats = computeCategoryStats();
    const sig = state.hasScanned
      ? stats.map((c) => `${c.key}:${c.count}:${c.size}`).join("|")
      : "__unscanned__";

    if (sig !== state.sidebarSignature) {
      state.sidebarSignature = sig;
      if (!state.hasScanned) {
        catWrap.innerHTML = `<div class="nav-empty-hint">Выполните сканирование</div>`;
      } else if (stats.length === 0) {
        catWrap.innerHTML = `<div class="nav-empty-hint">Всё чисто</div>`;
      } else {
        catWrap.innerHTML = stats
          .map((c) => {
            const viewId = `cat:${c.key}`;
            const rightText = c.size > 0 ? formatBytes(c.size) : `${c.count}`;
            return `
              <button class="nav-item" data-view="${esc(viewId)}">
                <span class="nav-dot" style="background:${esc(c.color)}"></span>
                <span class="nav-label">${esc(c.label)}</span>
                <span class="nav-size">${esc(rightText)}</span>
              </button>
            `;
          })
          .join("");
      }
    }

    document.querySelectorAll(".sidebar .nav-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.view === state.view);
    });
  }

  function renderTopbar() {
    const totalGames = state.libraries.reduce((s, l) => s + (l.installed_count || 0), 0);
    const libSub = state.hasScanned
      ? `${pluralLibs(state.libraries.length)} • ${pluralGames(totalGames)}`
      : "Готов к анализу библиотек Steam";

    const isFindingsView = state.view === "all" || state.view === "games" || state.view.startsWith("cat:");
    $("topbarSearchWrap").classList.toggle("hidden", !isFindingsView);
    $("inspectorToggleBtn").classList.toggle("hidden", !isFindingsView && state.view !== "search");
    $("inspectorToggleBtn").classList.toggle("active", state.inspectorOpen);

    if (state.view === "overview") {
      $("viewTitle").textContent = "Обзор";
      $("viewSubtitle").textContent = libSub;
    } else if (state.view === "all") {
      $("viewTitle").textContent = "Все объекты";
      $("viewSubtitle").textContent = `${pluralObjects(state.findings.length)} • ${formatBytes(state.findings.reduce((s, f) => s + f.size_bytes, 0))}`;
    } else if (state.view === "games") {
      const gg = computeGameGroups();
      const multi = gg.games.filter((g) => g.items.length >= 2).length;
      const gamesBytes = gg.games.reduce((s, g) => s + g.totalBytes, 0);
      $("viewTitle").textContent = "По играм";
      $("viewSubtitle").textContent = `${pluralGames(gg.games.length)} (${multi} с 2+ следами) • ${formatBytes(gamesBytes)}`;
    } else if (state.view.startsWith("cat:")) {
      const key = state.view.slice(4);
      const meta = CATEGORY_META[key] || { label: key };
      const items = state.findings.filter((f) => f.category_key === key);
      $("viewTitle").textContent = meta.label;
      $("viewSubtitle").textContent = `${pluralObjects(items.length)} • ${formatBytes(items.reduce((s, f) => s + f.size_bytes, 0))}`;
    } else if (state.view === "search") {
      $("viewTitle").textContent = "Поиск игры";
      $("viewSubtitle").textContent = "Глубокий поиск следов по названию";
    } else if (state.view === "exclusions") {
      $("viewTitle").textContent = "Исключения";
      $("viewSubtitle").textContent = `${pluralObjects(state.settings.exclusions.length)}`;
    } else if (state.view === "history") {
      $("viewTitle").textContent = "История";
      $("viewSubtitle").textContent = `Освобождено всего: ${formatBytes(state.history.total_freed_bytes)}`;
    }

    // Scan button
    const scanBtn = $("scanBtn");
    if (state.busy && state.busyMode === "scan") {
      $("scanBtnIcon").innerHTML = ICONS.stop;
      $("scanBtnLabel").textContent = "Остановить";
      scanBtn.className = "btn btn-secondary";
      scanBtn.disabled = false;
    } else {
      $("scanBtnIcon").innerHTML = ICONS.refresh;
      $("scanBtnLabel").textContent = state.hasScanned ? "Обновить" : "Сканировать";
      scanBtn.className = "btn btn-primary";
      scanBtn.disabled = state.busy;
    }
  }

  function renderOverview() {
    const totalBytes = state.findings.reduce((s, f) => s + f.size_bytes, 0);
    const safeItems = state.findings.filter((f) => f.selected_by_default);
    const safeBytes = safeItems.reduce((s, f) => s + f.size_bytes, 0);
    const selItems = state.findings.filter((f) => state.selectedPaths.has(normPath(f.path)));
    const selBytes = selItems.reduce((s, f) => s + f.size_bytes, 0);

    $("heroEyebrow").textContent = state.hasScanned
      ? (state.findings.length > 0 ? "ДОСТУПНО К ОСВОБОЖДЕНИЮ" : "СИСТЕМА В ПОРЯДКЕ")
      : "АНАЛИЗ СИСТЕМЫ";
    $("heroTotalSize").textContent = formatBytes(totalBytes);
    $("heroTotalMeta").textContent = state.hasScanned
      ? (state.findings.length > 0
          ? `Найдено ${pluralObjects(state.findings.length)} в ${computeCategoryStats().length} категориях`
          : "Остаточных файлов и хвостов не обнаружено")
      : "Нажмите «Сканировать», чтобы проверить библиотеки Steam и профиль Windows";

    $("heroSafeSize").textContent = formatBytes(safeBytes);
    $("heroSafeCount").textContent = `(${safeItems.length})`;
    $("heroSelectedSize").textContent = formatBytes(selBytes);

    if (state.excludedSkipped > 0) {
      $("heroExcludedStat").classList.remove("hidden");
      $("heroExcludedCount").textContent = String(state.excludedSkipped);
    } else {
      $("heroExcludedStat").classList.add("hidden");
    }

    const smartBtn = $("smartCleanBtn");
    smartBtn.disabled = state.busy || safeItems.length === 0;
    $("smartCleanLabel").textContent =
      safeItems.length > 0
        ? `Умная очистка (${formatBytes(safeBytes)})`
        : "Умная очистка";
    $("reviewAllBtn").disabled = !state.hasScanned || state.findings.length === 0;

    // Storage Breakdown Bar
    const stats = computeCategoryStats();
    const bar = $("storageBar");
    const legend = $("storageLegend");
    $("storageTotalLabel").textContent = formatBytes(totalBytes);
    const hoverLabel = $("storageHoverLabel");
    const sizedStats = stats.filter((c) => c.size > 0);

    if (sizedStats.length === 0 || totalBytes <= 0) {
      bar.innerHTML = `<div class="storage-bar-empty"></div>`;
      legend.innerHTML = state.hasScanned
        ? `<span class="muted" style="font-size:12px">Файлов с ненулевым размером не найдено.</span>`
        : `<span class="muted" style="font-size:12px">Данные появятся после первого сканирования.</span>`;
    } else {
      bar.innerHTML = sizedStats
        .map((c) => {
          const pct = Math.max(1.2, (c.size / totalBytes) * 100);
          return `<div class="storage-seg" data-cat="${esc(c.key)}" style="width:${pct.toFixed(2)}%;background:${esc(c.color)}" title="${esc(c.label)}: ${esc(formatBytes(c.size))}"></div>`;
        })
        .join("");

      legend.innerHTML = stats
        .map(
          (c) => `
          <button class="legend-item" data-cat="${esc(c.key)}">
            <span class="legend-dot" style="background:${esc(c.color)}"></span>
            <span>${esc(c.label)}</span>
            <span class="legend-val">${esc(c.size > 0 ? formatBytes(c.size) : `${c.count} шт.`)}</span>
          </button>`
        )
        .join("");

      const highlight = (catKey) => {
        if (!catKey) {
          bar.classList.remove("dimming");
          bar.querySelectorAll(".storage-seg").forEach((s) => s.classList.remove("hot"));
          hoverLabel.textContent = "Наведите на сегмент, чтобы увидеть размер категории";
          return;
        }
        const c = stats.find((x) => x.key === catKey);
        bar.classList.add("dimming");
        bar.querySelectorAll(".storage-seg").forEach((s) => {
          s.classList.toggle("hot", s.dataset.cat === catKey);
        });
        if (c) {
          const share = totalBytes > 0 ? ((c.size / totalBytes) * 100).toFixed(1) : "0";
          hoverLabel.textContent = `${c.label} — ${formatBytes(c.size)} (${share}%, ${pluralObjects(c.count)})`;
        }
      };

      bar.querySelectorAll(".storage-seg").forEach((seg) => {
        seg.addEventListener("mouseenter", () => highlight(seg.dataset.cat));
        seg.addEventListener("mouseleave", () => highlight(null));
        seg.addEventListener("click", () => setView(`cat:${seg.dataset.cat}`));
      });
      legend.querySelectorAll(".legend-item").forEach((item) => {
        item.addEventListener("mouseenter", () => highlight(item.dataset.cat));
        item.addEventListener("mouseleave", () => highlight(null));
        item.addEventListener("click", () => setView(`cat:${item.dataset.cat}`));
      });
    }

    // Bento Grid
    const bento = $("overviewBento");
    $("categoriesMeta").textContent = stats.length ? `${stats.length} активн.` : "";
    if (!state.hasScanned) {
      bento.innerHTML = `<div class="grouped-list" style="grid-column:1/-1"><div class="grouped-empty">Запустите сканирование, чтобы увидеть разбивку по категориям.</div></div>`;
    } else if (stats.length === 0) {
      bento.innerHTML = `<div class="grouped-list" style="grid-column:1/-1"><div class="grouped-empty">Отлично! Остатков удалённых игр не найдено.</div></div>`;
    } else {
      bento.innerHTML = stats
        .map((c) => {
          const sub =
            c.key === "registry_orphan" && !state.isAdmin
              ? "Нужны права администратора"
              : c.key === "userdata_orphan" || c.key === "profile_leftover"
                ? "Проверьте сохранения вручную"
                : c.key === "anticheat_leftover"
                  ? "Проверьте игры вне Steam"
                  : c.key === "launcher_leftover"
                    ? "Epic, EA, Ubisoft, GOG"
                    : c.key === "crash_dumps" && c.safeCount === 0
                  ? "Только сторонние (сняты)"
                  : c.safeCount > 0
                    ? `Рекомендовано: ${c.safeCount}`
                    : "Опциональный кэш";
          return `
            <button class="bento-card" data-cat="${esc(c.key)}">
              <div class="bento-top">
                <span class="bento-icon" style="background:${esc(c.color)}">${ICONS[c.icon] || ICONS.folder}</span>
                <span class="bento-count">${c.count}</span>
              </div>
              <div>
                <div class="bento-name">${esc(c.label)}</div>
                <div class="bento-size">${esc(c.size > 0 ? formatBytes(c.size) : pluralObjects(c.count))}</div>
              </div>
              <div class="bento-foot">${esc(sub)}</div>
            </button>
          `;
        })
        .join("");

      bento.querySelectorAll(".bento-card").forEach((card) => {
        card.addEventListener("click", () => setView(`cat:${card.dataset.cat}`));
      });
    }

    // Steam Libraries List
    const libsEl = $("librariesList");
    if (state.libraries.length === 0) {
      libsEl.innerHTML = `<div class="grouped-empty">${
        state.hasScanned
          ? "Папка Steam не найдена. Укажите путь вручную через «Изменить путь…»."
          : "Библиотеки будут определены при сканировании."
      }</div>`;
    } else {
      libsEl.innerHTML = state.libraries
        .map((lib) => {
          const total = lib.disk_total_bytes || 0;
          const free = lib.disk_free_bytes || 0;
          const usedPct = total > 0 ? Math.min(100, Math.max(0, ((total - free) / total) * 100)) : 0;
          const diskHtml =
            total > 0
              ? `<div class="disk-meter">
                   <div class="disk-meter-bar"><div class="disk-meter-fill" style="width:${usedPct.toFixed(1)}%"></div></div>
                   <div class="disk-meter-label">Свободно ${esc(formatBytes(free))} из ${esc(formatBytes(total))}</div>
                 </div>`
              : "";
          return `
            <div class="grouped-row">
              <span class="lib-icon">${ICONS.drive}</span>
              <div class="lib-info">
                <div class="lib-path">${esc(lib.path)}</div>
                <div class="lib-meta">Установлено: ${esc(pluralGames(lib.installed_count))}</div>
              </div>
              ${diskHtml}
            </div>
          `;
        })
        .join("");
    }
  }

  function renderFindingsRow(f, maxBytes, selSet, isSearchView = false) {
    const key = normPath(f.path);
    const checked = selSet.has(key);
    const focused = state.focusedPath === key;
    const meta = CATEGORY_META[f.category_key] || { icon: "folder", color: "#8E8E93", label: f.category_short };
    const barPct = maxBytes > 0 && f.size_bytes > 0 ? Math.max(4, (f.size_bytes / maxBytes) * 100) : 0;
    const needsAdminBadge = f.requires_admin && !state.isAdmin;
    const isThirdPartyDump = f.category_key === "crash_dumps" && f.is_steam_related === false;
    const statusHtml = needsAdminBadge
      ? `<span class="badge admin" title="Требуются права администратора">${ICONS.lock} Админ</span>`
      : isThirdPartyDump
        ? `<span class="badge thirdparty" title="Дамп сторонней программы (не Steam), снят с автовыбора">Не Steam</span>`
        : `<span class="badge ${esc(f.confidence)}">${esc(CONF_LABEL[f.confidence] || f.confidence)}</span>`;

    return `
      <div class="finding-row ${focused ? "focused" : ""}" data-path="${esc(f.path)}" data-source="${isSearchView ? "search" : "main"}" role="listitem">
        <div class="col-check">
          <button class="mac-check ${checked ? "checked" : ""}" data-toggle="1" aria-label="Выбрать ${esc(f.display_target)}"></button>
        </div>
        <div class="col-name">
          <span class="row-cat-dot" style="background:${esc(meta.color)}22;color:${esc(meta.color)}">${ICONS[meta.icon] || ICONS.folder}</span>
          <div class="row-titles">
            <div class="row-title">${esc(f.display_target)}</div>
            <div class="row-path">${esc(f.path)}</div>
          </div>
        </div>
        <div class="col-cat">${esc(meta.label)}</div>
        <div class="col-status">${statusHtml}</div>
        <div class="col-size">
          <div class="size-text ${f.size_bytes === 0 ? "zero" : ""}">${esc(formatBytes(f.size_bytes))}</div>
          ${barPct > 0 ? `<div class="size-bar-track"><div class="size-bar-fill" style="width:${barPct.toFixed(1)}%;background:${esc(meta.color)}"></div></div>` : ""}
        </div>
        <div class="col-actions">
          ${!f.is_registry ? `<button class="row-act-btn" data-open="1" title="Открыть в Проводнике">${ICONS.folder}</button>` : `<button class="row-act-btn" data-copy="1" title="Копировать путь">${ICONS.copy}</button>`}
          <button class="row-act-btn" data-exclude="1" title="Добавить в исключения">${ICONS.eyeOff}</button>
        </div>
      </div>
    `;
  }

  // O(1) in-place UI sync helpers (no full-table innerHTML rebuild on checkbox/focus clicks!)
  function syncHeaderCheckbox() {
    const hdrChk = $("headerCheckBtn");
    if (!hdrChk) return;
    const rows = $("findingsList").children;
    const total = rows.length;
    let checkedCount = 0;
    for (let i = 0; i < total; i++) {
      const p = rows[i].dataset.path;
      if (p && state.selectedPaths.has(normPath(p))) checkedCount++;
    }
    hdrChk.classList.toggle("checked", total > 0 && checkedCount === total);
    hdrChk.classList.toggle("indeterminate", checkedCount > 0 && checkedCount < total);
  }

  function syncVisibleCheckboxes(container, selSet) {
    const rows = container.children;
    for (let i = 0; i < rows.length; i++) {
      const row = rows[i];
      const chk = row.querySelector("[data-toggle]");
      if (chk && row.dataset.path) {
        chk.classList.toggle("checked", selSet.has(normPath(row.dataset.path)));
      }
    }
    if (container.id === "findingsList") syncHeaderCheckbox();
    renderDock();
  }

  function toggleRowSelection(row, key, selSet, isSearchView) {
    const nowChecked = !selSet.has(key);
    if (nowChecked) selSet.add(key);
    else selSet.delete(key);
    const chk = row.querySelector("[data-toggle]");
    if (chk) chk.classList.toggle("checked", nowChecked);
    if (!isSearchView) syncHeaderCheckbox();
    renderDock();
  }

  function setupDelegatedList(container, isSearchView) {
    const getPoolMap = () => (isSearchView ? state.searchByPath : state.findingsByPath);
    const getSelSet = () => (isSearchView ? state.searchSelected : state.selectedPaths);

    container.addEventListener("click", (e) => {
      const row = e.target.closest(".finding-row");
      if (!row || !container.contains(row)) return;
      const key = normPath(row.dataset.path);
      const item = getPoolMap().get(key);
      if (!item) return;

      if (e.target.closest("[data-toggle]")) {
        toggleRowSelection(row, key, getSelSet(), isSearchView);
        return;
      }
      if (e.target.closest("[data-open]")) {
        openInExplorer(item);
        return;
      }
      if (e.target.closest("[data-copy]")) {
        copyPath(item.path);
        return;
      }
      if (e.target.closest("[data-exclude]")) {
        addExclusion(item.path);
        return;
      }

      const prev = container.querySelector(".finding-row.focused");
      if (prev && prev !== row) prev.classList.remove("focused");
      row.classList.add("focused");
      state.focusedPath = key;
      const wasOpen = state.inspectorOpen;
      state.inspectorOpen = true;
      renderInspector();
      if (!wasOpen) renderTopbar();
    });

    container.addEventListener("dblclick", (e) => {
      if (e.target.closest("button")) return;
      const row = e.target.closest(".finding-row");
      if (!row || !container.contains(row)) return;
      const key = normPath(row.dataset.path);
      toggleRowSelection(row, key, getSelSet(), isSearchView);
    });
  }

  function renderFindings() {
    // Contextual notice banner
    const notice = $("categoryNotice");
    const noticeIcon = $("categoryNoticeIcon");
    const noticeText = $("categoryNoticeText");
    const elevBtn = $("categoryElevateBtn");
    const dumpSwitchWrap = $("steamDumpsSwitchWrap");
    elevBtn.classList.add("hidden");
    dumpSwitchWrap.classList.add("hidden");
    notice.classList.add("hidden");
    notice.className = "inline-notice info hidden";

    if (state.view === "cat:registry_orphan" && !state.isAdmin) {
      notice.className = "inline-notice warning";
      noticeIcon.innerHTML = ICONS.lock;
      noticeText.innerHTML = `<strong>Для удаления ключей HKLM нужны права администратора.</strong> Перед удалением автоматически создаётся резервная копия <code>.reg</code>.`;
      elevBtn.classList.remove("hidden");
    } else if (state.view === "cat:userdata_orphan" || state.view === "cat:profile_leftover") {
      notice.className = "inline-notice warning";
      noticeIcon.innerHTML = ICONS.alert;
      noticeText.innerHTML = `<strong>Здесь могут быть локальные сохранения игр.</strong> Эти папки сняты с выбора по умолчанию — проверьте содержимое в Проводнике перед удалением.`;
    } else if (state.view === "cat:gpu_cache" || state.view === "cat:steam_cache") {
      notice.className = "inline-notice info";
      noticeIcon.innerHTML = ICONS.info;
      noticeText.innerHTML = `<strong>Безопасная очистка содержимого.</strong> Папка кэша остаётся на месте, а файлы, занятые системой или Steam, будут аккуратно пропущены. Кэш пересоздастся автоматически.`;
    } else if (state.view === "cat:launcher_leftover") {
      notice.className = "inline-notice info";
      noticeIcon.innerHTML = ICONS.grid;
      noticeText.innerHTML = `<strong>Кэши и хвосты других лаунчеров.</strong> Кэши установленных клиентов (CEF, webcache, логи) очищаются по содержимому и пересоздаются автоматически; папка сохранений Ubisoft не затрагивается.`;
    } else if (state.view === "cat:anticheat_leftover") {
      const hasAdminAc = state.findings.some((f) => f.category_key === "anticheat_leftover" && f.requires_admin);
      notice.className = "inline-notice warning";
      noticeIcon.innerHTML = ICONS.shieldAlert;
      noticeText.innerHTML = `<strong>Проверьте игры вне Steam.</strong> Античиты (EAC, BattlEye, EA AntiCheat) сняты с автовыбора.${
        hasAdminAc && !state.isAdmin ? " Для удаления файлов в <code>Program Files</code> нужны права администратора." : ""
      }`;
      if (hasAdminAc && !state.isAdmin) elevBtn.classList.remove("hidden");
    } else if (state.view === "cat:crash_dumps") {
      const allDumps = state.rawFindings.filter((f) => f.category_key === "crash_dumps");
      const steamDumps = allDumps.filter((f) => f.is_steam_related !== false);
      const otherDumps = allDumps.filter((f) => f.is_steam_related === false);
      const otherBytes = otherDumps.reduce((s, f) => s + f.size_bytes, 0);
      notice.className = "inline-notice info";
      noticeIcon.innerHTML = ICONS.bug;
      if (state.settings.steam_crashdumps_only) {
        noticeText.innerHTML = `<strong>Показаны только дампы Steam (${steamDumps.length}).</strong> ${
          otherDumps.length > 0
            ? `Скрыто сторонних дампов: ${otherDumps.length} (${esc(formatBytes(otherBytes))}).`
            : "Сторонних дампов не обнаружено."
        }`;
      } else if (otherDumps.length > 0) {
        noticeText.innerHTML = `<strong>Дампы Steam: ${steamDumps.length} • Сторонние: ${otherDumps.length} (${esc(formatBytes(otherBytes))}).</strong> Дампы не-Steam программ помечены и сняты с автовыбора.`;
      } else {
        noticeText.innerHTML = `<strong>Все найденные дампы (${steamDumps.length}) относятся к Steam или играм Steam.</strong>`;
      }
      $("steamDumpsOnlyToggle").checked = !!state.settings.steam_crashdumps_only;
      dumpSwitchWrap.classList.remove("hidden");
    }

    // Update segment & sort UI
    document.querySelectorAll("#confSegment .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.conf === state.confFilter);
    });
    $("sortSelect").value = `${state.sortKey}_${state.sortDir}`;
    document.querySelectorAll(".table-head .th-sort").forEach((th) => {
      th.classList.toggle("active", th.dataset.sort === state.sortKey);
    });

    const visible = getVisibleFindings();
    const listEl = $("findingsList");
    const emptyEl = $("findingsEmpty");
    $("findingsTableCard").classList.toggle("hide-cat", state.view.startsWith("cat:"));

    // Header tri-state checkbox
    const hdrChk = $("headerCheckBtn");
    const selVisibleCount = visible.filter((f) => state.selectedPaths.has(normPath(f.path))).length;
    hdrChk.classList.remove("checked", "indeterminate");
    if (visible.length > 0 && selVisibleCount === visible.length) {
      hdrChk.classList.add("checked");
    } else if (selVisibleCount > 0) {
      hdrChk.classList.add("indeterminate");
    }

    if (visible.length === 0) {
      listEl.innerHTML = "";
      emptyEl.classList.remove("hidden");
      const hiddenOnlyMsg =
        state.view === "cat:crash_dumps" &&
        state.settings.steam_crashdumps_only &&
        state.hiddenThirdPartyDumps > 0;
      $("findingsEmptyTitle").textContent = hiddenOnlyMsg
        ? "Дампов Steam не найдено"
        : state.hasScanned
          ? (state.filterText || state.confFilter !== "all" ? "Нет совпадений по фильтру" : "Всё чисто")
          : "Сканирование ещё не выполнялось";
      $("findingsEmptyDesc").textContent = hiddenOnlyMsg
        ? `Скрыто ${pluralObjects(state.hiddenThirdPartyDumps)} сторонних программ (${formatBytes(state.hiddenThirdPartyDumpBytes)}). Выключите переключатель «Только Steam-дампы» выше, чтобы увидеть их.`
        : state.hasScanned
          ? (state.filterText || state.confFilter !== "all"
              ? "Попробуйте изменить запрос или сбросить фильтр статуса."
              : "В этой категории остаточных файлов не найдено.")
          : "Нажмите «Сканировать» в правом верхнем углу.";
      return;
    }

    emptyEl.classList.add("hidden");
    const maxBytes = visible.reduce((m, f) => Math.max(m, f.size_bytes), 0);
    listEl.innerHTML = visible.map((f) => renderFindingsRow(f, maxBytes, state.selectedPaths, false)).join("");
    syncHeaderCheckbox();
  }

  function renderGameCardHtml(grp, maxGroupBytes) {
    const isOpen = state.expandedGames.has(grp.key);
    let selCount = 0;
    for (const it of grp.items) {
      if (state.selectedPaths.has(normPath(it.path))) selCount++;
    }
    const chkClass =
      selCount === grp.items.length && grp.items.length > 0
        ? "checked"
        : selCount > 0
          ? "indeterminate"
          : "";

    const avatarInner = grp.isSystem
      ? ICONS[grp.icon] || ICONS.folder
      : esc(makeInitials(grp.name));
    const avatarBg = grp.allRegistry ? "var(--bg-input)" : `${esc(grp.color)}24`;
    const avatarFg = grp.allRegistry ? "var(--text-secondary)" : esc(grp.color);

    const catTagsHtml = grp.categories
      .map(
        (c) => `<span class="game-cat-tag"><span class="game-cat-dot" style="background:${esc(c.color)}"></span>${esc(c.label)}</span>`
      )
      .join("");

    let compBarHtml = "";
    if (grp.totalBytes > 0 && maxGroupBytes > 0) {
      const totalShare = Math.max(5, (grp.totalBytes / maxGroupBytes) * 100);
      const segs = grp.categories
        .filter((c) => c.bytes > 0)
        .map((c) => {
          const w = (c.bytes / grp.totalBytes) * totalShare;
          return `<span class="game-comp-seg" style="width:${w.toFixed(1)}%;background:${esc(c.color)}"></span>`;
        })
        .join("");
      compBarHtml = `<div class="game-comp-bar">${segs}</div>`;
    }

    const childRowsHtml = grp.items
      .map((f) => {
        const key = normPath(f.path);
        const checked = state.selectedPaths.has(key);
        const focused = state.focusedPath === key;
        const meta = CATEGORY_META[f.category_key] || { icon: "folder", color: "#8E8E93", label: f.category_short };
        const needsAdminBadge = f.requires_admin && !state.isAdmin;
        const isThirdPartyDump = f.category_key === "crash_dumps" && f.is_steam_related === false;
        const statusHtml = needsAdminBadge
          ? `<span class="badge admin" title="Требуются права администратора">${ICONS.lock} Админ</span>`
          : isThirdPartyDump
            ? `<span class="badge thirdparty">Не Steam</span>`
            : `<span class="badge ${esc(f.confidence)}">${esc(CONF_LABEL[f.confidence] || f.confidence)}</span>`;
        const rowPrimary = grp.isSystem ? f.display_target : meta.label;
        return `
          <div class="game-child-row ${focused ? "focused" : ""}" data-path="${esc(f.path)}">
            <div class="col-check">
              <button class="mac-check ${checked ? "checked" : ""}" data-child-toggle="1" aria-label="Выбрать ${esc(f.display_target)}"></button>
            </div>
            <div class="col-name">
              <span class="row-cat-dot" style="background:${esc(meta.color)}22;color:${esc(meta.color)}">${ICONS[meta.icon] || ICONS.folder}</span>
              <div class="row-titles">
                <div class="row-title">${esc(rowPrimary)}</div>
                <div class="row-path" title="${esc(f.path)}">${esc(f.path)}</div>
              </div>
            </div>
            <div class="col-status">${statusHtml}</div>
            <div class="col-size">
              <div class="size-text ${f.size_bytes === 0 ? "zero" : ""}">${esc(formatBytes(f.size_bytes))}</div>
            </div>
            <div class="col-actions">
              ${!f.is_registry ? `<button class="row-act-btn" data-open="1" title="Открыть в Проводнике">${ICONS.folder}</button>` : `<button class="row-act-btn" data-copy="1" title="Копировать путь">${ICONS.copy}</button>`}
              <button class="row-act-btn" data-exclude="1" title="Добавить в исключения">${ICONS.eyeOff}</button>
            </div>
          </div>
        `;
      })
      .join("");

    const badgesHtml = [
      grp.hasSaves ? `<span class="badge medium" title="Содержит userdata или папку профиля — проверьте сохранения">Сейвы</span>` : "",
      grp.hasAdmin && grp.allRegistry ? `<span class="badge admin">${ICONS.lock} Админ</span>` : "",
      `<span class="game-count-pill">${esc(pluralObjects(grp.items.length))}</span>`,
    ].join("");

    return `
      <article class="game-card ${isOpen ? "open" : ""}" data-group-key="${esc(grp.key)}" role="listitem">
        <div class="game-card-head" data-group-head="1">
          <div class="col-check">
            <button class="mac-check ${chkClass}" data-group-toggle="1" aria-label="Выбрать все объекты ${esc(grp.name)}"></button>
          </div>
          <span class="game-chevron">${ICONS.chevronRight}</span>
          <span class="game-avatar" style="background:${avatarBg};color:${avatarFg}">${avatarInner}</span>
          <div class="game-head-info">
            <div class="game-title-row">
              <span class="game-title">${esc(grp.name)}</span>
              ${grp.appId ? `<span class="game-appid">${esc(grp.appId)}</span>` : ""}
            </div>
            <div class="game-cats-line">${catTagsHtml}</div>
          </div>
          <div class="game-head-badges">${badgesHtml}</div>
          <div class="game-size-col">
            <div class="game-size-text ${grp.totalBytes === 0 ? "zero" : ""}">${esc(formatBytes(grp.totalBytes))}</div>
            ${compBarHtml}
          </div>
        </div>
        <div class="game-card-body">${childRowsHtml}</div>
      </article>
    `;
  }

  function syncGameCardCheckbox(card) {
    const childRows = card.querySelectorAll(".game-child-row");
    const total = childRows.length;
    let checked = 0;
    for (let i = 0; i < total; i++) {
      const r = childRows[i];
      const isSel = state.selectedPaths.has(normPath(r.dataset.path));
      if (isSel) checked++;
      const cbtn = r.querySelector("[data-child-toggle]");
      if (cbtn) cbtn.classList.toggle("checked", isSel);
    }
    const gbtn = card.querySelector("[data-group-toggle]");
    if (gbtn) {
      gbtn.classList.toggle("checked", total > 0 && checked === total);
      gbtn.classList.toggle("indeterminate", checked > 0 && checked < total);
    }
  }

  function syncAllGameCardsCheckboxes() {
    document.querySelectorAll("#gamesList .game-card, #systemGroupsList .game-card").forEach(syncGameCardCheckbox);
    renderDock();
  }

  function setupDelegatedGameCards(container) {
    container.addEventListener("click", (e) => {
      const card = e.target.closest(".game-card");
      if (!card || !container.contains(card)) return;
      const gkey = card.dataset.groupKey;

      // Group header tri-state checkbox
      if (e.target.closest("[data-group-toggle]")) {
        const rows = card.querySelectorAll(".game-child-row");
        let allSel = rows.length > 0;
        for (let i = 0; i < rows.length; i++) {
          if (!state.selectedPaths.has(normPath(rows[i].dataset.path))) {
            allSel = false;
            break;
          }
        }
        for (let i = 0; i < rows.length; i++) {
          const k = normPath(rows[i].dataset.path);
          if (allSel) state.selectedPaths.delete(k);
          else state.selectedPaths.add(k);
        }
        syncGameCardCheckbox(card);
        renderDock();
        return;
      }

      // Expand / collapse card header
      if (e.target.closest("[data-group-head]")) {
        const nowOpen = !card.classList.contains("open");
        card.classList.toggle("open", nowOpen);
        if (nowOpen) state.expandedGames.add(gkey);
        else state.expandedGames.delete(gkey);
        return;
      }

      // Child row actions
      const row = e.target.closest(".game-child-row");
      if (!row) return;
      const key = normPath(row.dataset.path);
      const item = state.findingsByPath.get(key);
      if (!item) return;

      if (e.target.closest("[data-child-toggle]")) {
        if (state.selectedPaths.has(key)) state.selectedPaths.delete(key);
        else state.selectedPaths.add(key);
        syncGameCardCheckbox(card);
        renderDock();
        return;
      }
      if (e.target.closest("[data-open]")) {
        openInExplorer(item);
        return;
      }
      if (e.target.closest("[data-copy]")) {
        copyPath(item.path);
        return;
      }
      if (e.target.closest("[data-exclude]")) {
        addExclusion(item.path);
        return;
      }

      document.querySelectorAll("#view-games .game-child-row.focused").forEach((r) => {
        if (r !== row) r.classList.remove("focused");
      });
      row.classList.add("focused");
      state.focusedPath = key;
      const wasOpen = state.inspectorOpen;
      state.inspectorOpen = true;
      renderInspector();
      if (!wasOpen) renderTopbar();
    });

    container.addEventListener("dblclick", (e) => {
      if (e.target.closest("button")) return;
      const row = e.target.closest(".game-child-row");
      const card = e.target.closest(".game-card");
      if (!row || !card) return;
      const key = normPath(row.dataset.path);
      if (state.selectedPaths.has(key)) state.selectedPaths.delete(key);
      else state.selectedPaths.add(key);
      syncGameCardCheckbox(card);
      renderDock();
    });
  }

  function renderGamesView() {
    document.querySelectorAll("#gamesFilterSegment .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.gf === state.gamesFilter);
    });
    $("gamesSortSelect").value = state.gamesSort;

    const { games, systems } = getVisibleGameGroups();
    const listEl = $("gamesList");
    const emptyEl = $("gamesEmpty");

    if (games.length === 0) {
      listEl.innerHTML = "";
      emptyEl.classList.remove("hidden");
      $("gamesEmptyTitle").textContent = state.hasScanned
        ? (state.filterText || state.gamesFilter !== "all" ? "Нет игр по фильтру" : "Остатков игр не найдено")
        : "Сканирование ещё не выполнялось";
      $("gamesEmptyDesc").textContent = state.hasScanned
        ? (state.filterText || state.gamesFilter !== "all"
            ? "Попробуйте изменить запрос или выбрать вкладку «Все»."
            : "Все папки игр и записи реестра чисты.")
        : "Нажмите «Сканировать» в правом верхнем углу.";
    } else {
      emptyEl.classList.add("hidden");
      const maxGameB = games.reduce((m, g) => Math.max(m, g.totalBytes), 0);
      listEl.innerHTML = games.map((g) => renderGameCardHtml(g, maxGameB)).join("");
    }

    const sysSec = $("systemGroupsSection");
    const sysList = $("systemGroupsList");
    if (systems.length === 0) {
      sysSec.classList.add("hidden");
      sysList.innerHTML = "";
    } else {
      sysSec.classList.remove("hidden");
      const sysTotal = systems.reduce((s, g) => s + g.totalBytes, 0);
      const sysCount = systems.reduce((s, g) => s + g.items.length, 0);
      $("systemGroupsMeta").textContent = `${pluralObjects(sysCount)} • ${formatBytes(sysTotal)}`;
      const maxSysB = systems.reduce((m, g) => Math.max(m, g.totalBytes), 0);
      sysList.innerHTML = systems.map((g) => renderGameCardHtml(g, maxSysB)).join("");
    }
  }

  function renderGameSearch() {
    const wrap = $("gameSuggestionsWrap");
    const chips = $("gameSuggestions");
    if (state.uninstalledGames.length > 0) {
      wrap.classList.remove("hidden");
      chips.innerHTML = state.uninstalledGames
        .slice(0, 14)
        .map((name) => `<button type="button" class="sugg-chip" data-q="${esc(name)}">${esc(name)}</button>`)
        .join("");
      chips.querySelectorAll(".sugg-chip").forEach((c) => {
        c.addEventListener("click", () => {
          $("gameQueryInput").value = c.dataset.q;
          runDeepGameSearch(c.dataset.q);
        });
      });
    } else {
      wrap.classList.add("hidden");
    }

    const head = $("gameSearchResultsHead");
    const card = $("gameSearchTableCard");
    const empty = $("gameSearchEmpty");
    const listEl = $("gameSearchList");

    if (!state.searchQuery) {
      head.classList.add("hidden");
      card.classList.add("hidden");
      empty.classList.add("hidden");
      return;
    }

    if (state.searchResults.length === 0) {
      head.classList.add("hidden");
      card.classList.add("hidden");
      empty.classList.remove("hidden");
      return;
    }

    empty.classList.add("hidden");
    head.classList.remove("hidden");
    card.classList.remove("hidden");
    const totalB = state.searchResults.reduce((s, f) => s + f.size_bytes, 0);
    $("gameSearchResultsTitle").textContent = `«${state.searchQuery}» — найдено ${pluralObjects(state.searchResults.length)} (${formatBytes(totalB)})`;
    const maxB = state.searchResults.reduce((m, f) => Math.max(m, f.size_bytes), 0);
    listEl.innerHTML = state.searchResults.map((f) => renderFindingsRow(f, maxB, state.searchSelected, true)).join("");
  }

  function renderExclusions() {
    const list = state.settings.exclusions || [];
    $("clearExclusionsBtn").classList.toggle("hidden", list.length === 0);
    const el = $("exclusionsList");
    if (list.length === 0) {
      el.innerHTML = `<div class="grouped-empty">Список исключений пуст. Вы можете добавить любую папку здесь или нажать значок «глаз» напротив объекта в таблице.</div>`;
      return;
    }
    el.innerHTML = list
      .map(
        (p) => `
        <div class="grouped-row">
          <span class="lib-icon">${ICONS.shield}</span>
          <div class="lib-info">
            <div class="lib-path">${esc(p)}</div>
          </div>
          <button class="btn btn-ghost btn-sm" data-remove-excl="${esc(p)}">Убрать</button>
        </div>`
      )
      .join("");
    el.querySelectorAll("[data-remove-excl]").forEach((btn) => {
      btn.addEventListener("click", () => removeExclusion(btn.dataset.removeExcl));
    });
  }

  function renderHistory() {
    const h = state.history;
    $("histTotalFreed").textContent = formatBytes(h.total_freed_bytes || 0);
    $("histTotalDeleted").textContent = String(h.total_deleted || 0);
    $("histTotalErrors").textContent = String(h.total_errors || 0);

    const el = $("historyList");
    if (!h.entries || h.entries.length === 0) {
      el.innerHTML = `<div class="grouped-empty">История очисток пока пуста. Все выполненные операции автоматически записываются сюда.</div>`;
      return;
    }

    const modeBadge = (mode) => {
      if (mode === "ERROR") return `<span class="badge error">Ошибка</span>`;
      if (mode === "PERMANENT") return `<span class="badge medium">Навсегда</span>`;
      if (mode === "REGISTRY") return `<span class="badge low">Реестр</span>`;
      return `<span class="badge high">Корзина</span>`;
    };

    el.innerHTML = h.entries
      .map(
        (e) => `
        <div class="grouped-row">
          <div class="lib-info">
            <div class="lib-path">${esc(e.path)}</div>
            <div class="lib-meta">${esc(e.timestamp)} • ${esc(e.error || e.category)}</div>
          </div>
          <div style="display:flex;align-items:center;gap:10px;flex-shrink:0">
            ${modeBadge(e.mode)}
            <span class="size-text ${e.size_bytes === 0 ? "zero" : ""}" style="min-width:74px;text-align:right;font-variant-numeric:tabular-nums">${esc(e.size_text)}</span>
          </div>
        </div>`
      )
      .join("");
  }

  function renderInspector() {
    const panel = $("inspectorPanel");
    const allow = state.view === "all" || state.view === "games" || state.view.startsWith("cat:") || state.view === "search";
    panel.classList.toggle("hidden", !allow || !state.inspectorOpen);
    if (!allow || !state.inspectorOpen) return;

    const poolMap = state.view === "search" ? state.searchByPath : state.findingsByPath;
    const item = state.focusedPath ? poolMap.get(state.focusedPath) : null;
    const body = $("inspectorBody");

    if (!item) {
      body.innerHTML = `
        <div class="inspector-placeholder">
          <div class="empty-icon sm">${ICONS.info}</div>
          <p>Выберите любой объект в списке, чтобы увидеть подробности, дату изменения и полный путь.</p>
        </div>`;
      return;
    }

    const meta = CATEGORY_META[item.category_key] || { icon: "folder", color: "#8E8E93", label: item.category_short };
    const typeLabel = item.is_registry
      ? "Ключ реестра Windows"
      : item.contents_only
        ? "Папка кэша (очистка содержимого)"
        : item.is_dir
          ? "Папка"
          : "Файл";

    body.innerHTML = `
      <div class="insp-hero">
        <div class="insp-icon" style="background:${esc(meta.color)}">${ICONS[meta.icon] || ICONS.folder}</div>
        <div class="insp-title">${esc(item.display_target)}</div>
        <div class="insp-size">${esc(formatBytes(item.size_bytes))}</div>
      </div>

      <div class="insp-meta-list">
        <div class="insp-row">
          <span class="insp-key">Категория</span>
          <span class="insp-val">${esc(meta.label)}</span>
        </div>
        <div class="insp-row">
          <span class="insp-key">Статус</span>
          <span class="insp-val">
            ${item.category_key === "crash_dumps" && item.is_steam_related === false
              ? `<span class="badge thirdparty">Не Steam</span>`
              : `<span class="badge ${esc(item.confidence)}">${esc(CONF_LABEL[item.confidence])}</span>`}
            ${item.requires_admin && !state.isAdmin ? `<span class="badge admin" style="margin-left:4px">${ICONS.lock} Нужен админ</span>` : ""}
          </span>
        </div>
        <div class="insp-row">
          <span class="insp-key">Тип</span>
          <span class="insp-val">${esc(typeLabel)}</span>
        </div>
        ${item.app_id ? `<div class="insp-row"><span class="insp-key">Steam AppID</span><span class="insp-val"><code>${esc(item.app_id)}</code></span></div>` : ""}
        ${item.source_exe ? `<div class="insp-row"><span class="insp-key">Процесс (из дампа MDMP)</span><div class="insp-path-box">${esc(item.source_exe)}</div></div>` : ""}
        ${item.modified_ts ? `<div class="insp-row"><span class="insp-key">Изменён</span><span class="insp-val">${esc(formatDate(item.modified_ts))}</span></div>` : ""}
        <div class="insp-row">
          <span class="insp-key">Причина</span>
          <span class="insp-val">${esc(item.reason)}</span>
        </div>
        <div class="insp-row">
          <span class="insp-key">Полный путь</span>
          <div class="insp-path-box">${esc(item.path)}</div>
        </div>
      </div>

      <div class="insp-actions">
        ${!item.is_registry ? `<button class="btn btn-secondary" id="inspOpenBtn">${ICONS.folder} Показать в Проводнике</button>` : ""}
        <button class="btn btn-secondary" id="inspCopyBtn">${ICONS.copy} Копировать путь</button>
        <button class="btn btn-ghost" id="inspExcludeBtn">${ICONS.eyeOff} Добавить в исключения</button>
      </div>
    `;

    const openBtn = $("inspOpenBtn");
    if (openBtn) openBtn.addEventListener("click", () => openInExplorer(item));
    $("inspCopyBtn").addEventListener("click", () => copyPath(item.path));
    $("inspExcludeBtn").addEventListener("click", () => addExclusion(item.path));
  }

  function renderDock() {
    const dock = $("actionDock");
    const isMainList = state.view === "all" || state.view === "games" || state.view.startsWith("cat:");
    const isSearchList = state.view === "search" && state.searchResults.length > 0;
    dock.classList.toggle("hidden", !isMainList && !isSearchList);
    if (!isMainList && !isSearchList) return;

    const pool = isSearchList ? state.searchResults : state.findings;
    const selSet = isSearchList ? state.searchSelected : state.selectedPaths;
    const targets = pool.filter((f) => selSet.has(normPath(f.path)));
    const selBytes = targets.reduce((s, f) => s + f.size_bytes, 0);

    $("dockSelectedSize").textContent = formatBytes(selBytes);
    $("dockSelectedCount").textContent = `Выбрано ${pluralObjects(targets.length)} из ${pool.length}`;
    $("permanentToggle").checked = state.permanentDelete;
    $("permanentLabel").classList.toggle("danger-on", state.permanentDelete);

    const delBtn = $("deleteBtn");
    delBtn.disabled = state.busy || targets.length === 0;
    $("dryRunBtn").disabled = state.busy || targets.length === 0;
    $("exportBtn").disabled = pool.length === 0;

    if (state.permanentDelete) {
      delBtn.className = "btn btn-danger";
      $("deleteBtnLabel").textContent = "Удалить навсегда";
    } else {
      delBtn.className = "btn btn-primary";
      $("deleteBtnLabel").textContent = "В Корзину";
    }
  }

  function renderBusyState() {
    const rail = $("progressRail");
    const banner = $("activityBanner");
    if (state.busy) {
      banner.classList.remove("hidden");
      if (state.busyMode !== "delete") {
        rail.classList.add("indeterminate");
      }
    } else {
      banner.classList.add("hidden");
      rail.classList.remove("indeterminate");
      $("progressFill").style.width = "0%";
    }
  }

  function renderAllActive() {
    renderEnvStatus();
    renderSidebar();
    renderTopbar();
    renderBusyState();

    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    if (state.view === "overview") {
      $("view-overview").classList.add("active");
      renderOverview();
    } else if (state.view === "all" || state.view.startsWith("cat:")) {
      $("view-findings").classList.add("active");
      renderFindings();
    } else if (state.view === "games") {
      $("view-games").classList.add("active");
      renderGamesView();
    } else if (state.view === "search") {
      $("view-search").classList.add("active");
      renderGameSearch();
    } else if (state.view === "exclusions") {
      $("view-exclusions").classList.add("active");
      renderExclusions();
    } else if (state.view === "history") {
      $("view-history").classList.add("active");
      renderHistory();
    }

    renderInspector();
    renderDock();
  }

  function setView(viewId) {
    state.view = viewId;
    if (viewId === "history" && api()) {
      api().get_history().then((h) => {
        if (h) {
          state.history = h;
          renderHistory();
          renderTopbar();
        }
      }).catch(() => {});
    }
    $("contentScroll").scrollTop = 0;
    renderAllActive();
  }

  // Modal Sheet (Apple HIG compliant: destructive sheets NEVER confirm on Enter!)
  function openSheet({ title, bodyHtml, icon = null, iconKind = "info", actions = [], allowEnterConfirm = false }) {
    const backdrop = $("sheetBackdrop");
    const iconWrap = $("sheetIconWrap");
    if (icon && ICONS[icon]) {
      iconWrap.className = `sheet-icon-wrap ${iconKind}`;
      iconWrap.innerHTML = ICONS[icon];
      iconWrap.classList.remove("hidden");
    } else {
      iconWrap.classList.add("hidden");
    }
    $("sheetTitle").textContent = title;
    $("sheetBody").innerHTML = bodyHtml;

    const actionsEl = $("sheetActions");
    actionsEl.innerHTML = "";
    let primaryCb = null;
    for (const act of actions) {
      const btn = document.createElement("button");
      btn.className = `btn ${act.cls || "btn-secondary"}`;
      btn.textContent = act.label;
      btn.addEventListener("click", () => {
        closeSheet();
        if (act.onClick) act.onClick();
      });
      actionsEl.appendChild(btn);
      if (act.primary) primaryCb = act.onClick;
    }

    if (state.sheetKeyHandler) {
      window.removeEventListener("keydown", state.sheetKeyHandler);
    }
    state.sheetKeyHandler = (e) => {
      if (e.key === "Escape") {
        closeSheet();
      } else if (e.key === "Enter" && allowEnterConfirm && primaryCb) {
        e.preventDefault();
        closeSheet();
        primaryCb();
      }
    };
    window.addEventListener("keydown", state.sheetKeyHandler);
    backdrop.classList.remove("hidden");
  }

  function closeSheet() {
    $("sheetBackdrop").classList.add("hidden");
    if (state.sheetKeyHandler) {
      window.removeEventListener("keydown", state.sheetKeyHandler);
      state.sheetKeyHandler = null;
    }
  }

  // Settings Sheet
  function openSettings() {
    $("settingsSteamPath").value = state.settings.steam_path || "";
    $("settingsSteamPath").placeholder = state.detectedSteam || "Определяется автоматически";
    $("optSteamCache").checked = !!state.settings.include_steam_cache;
    $("optUserdata").checked = !!state.settings.include_userdata;
    $("optProfile").checked = !!state.settings.include_profile;
    $("optGpuCache").checked = !!state.settings.include_gpu_cache;
    $("optCrashdumps").checked = !!state.settings.include_crashdumps;
    $("optSteamDumpsOnly").checked = !!state.settings.steam_crashdumps_only;
    $("optLaunchers").checked = !!state.settings.include_launchers;
    $("optAnticheats").checked = !!state.settings.include_anticheats;
    $("optRegistry").checked = !!state.settings.include_registry;
    $("optAutoScan").checked = !!state.settings.auto_scan;
    $("optBackupReg").checked = !!state.settings.backup_registry;
    $("settingsDataDirSub").textContent = state.dataDir || "%APPDATA%\\OrphClean";
    applyAppearance(false);
    $("settingsBackdrop").classList.remove("hidden");
  }

  function closeSettings() {
    $("settingsBackdrop").classList.add("hidden");
  }

  // Backend Actions
  async function startScan() {
    if (!api()) return;
    if (state.busy && state.busyMode === "scan") {
      api().cancel_operation();
      $("activityText").textContent = "Остановка сканирования…";
      return;
    }
    if (state.busy) return;
    state.busy = true;
    state.busyMode = "scan";
    $("activityText").textContent = "Поиск библиотек Steam…";
    renderTopbar();
    renderBusyState();
    const res = await api().start_scan();
    if (res && res.error) {
      state.busy = false;
      state.busyMode = null;
      renderAllActive();
      openSheet({
        title: "Папка Steam не найдена",
        bodyHtml: `<p>${esc(res.error)}</p>`,
        icon: "alert",
        iconKind: "warn",
        actions: [
          { label: "Открыть настройки", cls: "btn-secondary", onClick: openSettings },
          { label: "Понятно", cls: "btn-primary", primary: true },
        ],
        allowEnterConfirm: true,
      });
    }
  }

  async function runDeepGameSearch(query) {
    const q = (query || "").trim();
    if (!q || !api() || state.busy) return;
    state.busy = true;
    state.busyMode = "search";
    state.searchQuery = q;
    $("activityText").textContent = `Глубокий поиск следов «${q}»…`;
    renderTopbar();
    renderBusyState();
    await api().start_game_search(q);
  }

  function confirmDelete(targets, { dryRun = false, permanent = state.permanentDelete } = {}) {
    if (!targets.length || state.busy) return;
    const totalB = targets.reduce((s, f) => s + f.size_bytes, 0);
    const hasSensitive = targets.some(
      (f) => f.category_key === "userdata_orphan" || f.category_key === "profile_leftover"
    );
    const hasReg = targets.some((f) => f.is_registry);
    const blockedAdmin = targets.filter((f) => f.requires_admin && !state.isAdmin).length;
    const hasCache = targets.some((f) => f.contents_only);

    if (dryRun) {
      executeDelete(targets, permanent, true);
      return;
    }

    const actionText = permanent ? "Удалить навсегда" : "Переместить в Корзину";
    let notes = "";
    if (permanent) {
      notes += `<div class="sheet-box-note danger"><strong>Внимание:</strong> файлы будут удалены безвозвратно, минуя Корзину Windows.</div>`;
    }
    if (hasSensitive) {
      notes += `<div class="sheet-box-note warn">Среди выбранного есть папки <strong>userdata</strong> или <strong>профиля Windows</strong> — убедитесь, что нужные сохранения в Steam Cloud или скопированы.</div>`;
    }
    if (hasReg) {
      const bakNote = state.settings.backup_registry
        ? "Перед удалением ключей реестра будет автоматически создана резервная копия <code>.reg</code>."
        : "Резервное копирование реестра отключено в настройках.";
      notes += `<div class="sheet-box-note">${bakNote}</div>`;
    }
    if (blockedAdmin > 0) {
      notes += `<div class="sheet-box-note warn">${pluralObjects(blockedAdmin)} в реестре HKLM требуют прав администратора и не смогут быть удалены без перезапуска (UAC).</div>`;
    }
    if (hasCache && state.steamRunning) {
      notes += `<div class="sheet-box-note">Steam сейчас запущен — занятые файлы кэша будут пропущены автоматически.</div>`;
    }

    openSheet({
      title: `${actionText} (${formatBytes(totalB)})?`,
      bodyHtml: `<p>Будет обработано: <strong>${esc(pluralObjects(targets.length))}</strong>.</p>${notes}`,
      icon: permanent ? "alert" : "trash",
      iconKind: permanent ? "danger" : "info",
      allowEnterConfirm: !permanent, // Destructive delete NEVER triggers on accidental Enter
      actions: [
        { label: "Отмена", cls: "btn-secondary" },
        {
          label: actionText,
          cls: permanent ? "btn-danger" : "btn-primary",
          primary: !permanent,
          onClick: () => executeDelete(targets, permanent, false),
        },
      ],
    });
  }

  async function executeDelete(targets, permanent, dryRun) {
    if (!api()) return;
    state.busy = true;
    state.busyMode = "delete";
    $("progressRail").classList.remove("indeterminate");
    $("progressFill").style.width = "4%";
    $("activityText").textContent = dryRun ? "Выполняется симуляция…" : "Подготовка к очистке…";
    renderTopbar();
    renderBusyState();
    const paths = targets.map((t) => t.path);
    const source = state.view === "search" ? "search" : "main";
    await api().start_delete(paths, permanent, dryRun, source);
  }

  async function openInExplorer(item) {
    if (!api()) return;
    const res = await api().open_in_explorer(item.path, !!item.is_registry);
    if (res && res.error) showToast(res.error);
  }

  async function copyPath(p) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(p);
      } else if (api()) {
        await api().copy_to_clipboard(p);
      }
      showToast("Путь скопирован в буфер обмена");
    } catch {
      if (api()) {
        await api().copy_to_clipboard(p);
        showToast("Путь скопирован в буфер обмена");
      }
    }
  }

  async function addExclusion(p) {
    const key = normPath(p);
    if (state.settings.exclusions.some((x) => normPath(x) === key)) {
      showToast("Уже в списке исключений");
      return;
    }
    const updated = [...state.settings.exclusions, p];
    await persistSettings({ exclusions: updated });
    state.rawFindings = state.rawFindings.filter((f) => normPath(f.path) !== key);
    applyGlobalFilters();
    state.searchResults = state.searchResults.filter((f) => normPath(f.path) !== key);
    rebuildSearchIndex();
    state.selectedPaths.delete(key);
    state.searchSelected.delete(key);
    if (state.focusedPath === key) state.focusedPath = null;
    state.excludedSkipped += 1;
    renderAllActive();
    showToast("Добавлено в исключения");
  }

  async function removeExclusion(p) {
    const key = normPath(p);
    const updated = state.settings.exclusions.filter((x) => normPath(x) !== key);
    await persistSettings({ exclusions: updated });
    renderAllActive();
    showToast("Удалено из исключений (обновите скан)");
  }

  async function requestElevation() {
    if (!api() || state.isAdmin) return;
    const res = await api().relaunch_admin();
    if (res && res.error) {
      showToast(res.error);
    }
  }

  // Callbacks pushed from Python backend via window.evaluate_js
  window.__scOnProgress = (payload) => {
    if (payload.message) $("activityText").textContent = payload.message;
    if (payload.total > 0) {
      $("progressRail").classList.remove("indeterminate");
      const pct = Math.min(100, Math.max(4, (payload.current / payload.total) * 100));
      $("progressFill").style.width = `${pct.toFixed(1)}%`;
    }
  };

  window.__scOnScanDone = (payload) => {
    state.busy = false;
    state.busyMode = null;
    state.hasScanned = true;
    state.rawFindings = payload.findings || [];
    state.libraries = payload.libraries || [];
    state.uninstalledGames = payload.uninstalled_games || [];
    state.excludedSkipped = payload.excluded_skipped || 0;
    state.steamRunning = !!payload.steam_running;
    state.isAdmin = !!payload.is_admin;
    state.selectedPaths = new Set();
    applyGlobalFilters();
    state.selectedPaths = new Set(
      state.findings.filter((f) => f.selected_by_default).map((f) => normPath(f.path))
    );
    // If current category became empty after cleanup, return to overview gracefully
    if (state.view.startsWith("cat:")) {
      const key = state.view.slice(4);
      if (!state.findings.some((f) => f.category_key === key)) {
        state.view = "overview";
      }
    }
    renderAllActive();
    if (payload.cancelled) {
      showToast("Сканирование остановлено (показаны частичные результаты)");
    }
  };

  window.__scOnSearchDone = (payload) => {
    state.busy = false;
    state.busyMode = null;
    state.searchQuery = payload.query || state.searchQuery;
    state.searchResults = payload.findings || [];
    rebuildSearchIndex();
    state.searchSelected = new Set(
      state.searchResults.filter((f) => f.selected_by_default).map((f) => normPath(f.path))
    );
    renderAllActive();
  };

  window.__scOnDeleteDone = (payload) => {
    state.busy = false;
    state.busyMode = null;
    if (payload.history) state.history = payload.history;
    renderAllActive();

    const isDry = !!payload.dry_run;
    const errs = payload.errors || [];
    const partials = payload.partial_items || [];
    const heading = isDry
      ? "Результат симуляции (Dry-Run)"
      : payload.cancelled
        ? "Очистка остановлена"
        : errs.length > 0
          ? "Завершено с замечаниями"
          : "Место успешно освобождено";

    let html = `<p>${isDry ? "Будет обработано" : "Обработано объектов"}: <strong>${payload.deleted_count}</strong><br/>`;
    html += `${isDry ? "Будет освобождено" : "Освобождено места"}: <strong>${esc(formatBytes(payload.freed_bytes))}</strong></p>`;

    if (payload.registry_backup_path) {
      html += `<div class="sheet-box-note">Резервная копия реестра сохранена:<br/><code>${esc(payload.registry_backup_path)}</code></div>`;
    }
    if (partials.length > 0) {
      const skippedTotal = partials.reduce((s, p) => s + p.skipped, 0);
      html += `<div class="sheet-box-note">Частично очищено кэшей: ${partials.length} (пропущено ${skippedTotal} занятых системой файлов).</div>`;
    }
    if (errs.length > 0) {
      const preview = errs.slice(0, 8).map((e) => `• ${esc(e.path)}\n  ${esc(e.error)}`).join("\n");
      const more = errs.length > 8 ? `\n… и ещё ${errs.length - 8}` : "";
      html += `<div class="sheet-errors" style="white-space:pre-wrap">${preview}${more}</div>`;
    }

    openSheet({
      title: heading,
      bodyHtml: html,
      icon: errs.length > 0 ? "alert" : "checkCircle",
      iconKind: errs.length > 0 ? "warn" : (isDry ? "info" : "safe"),
      allowEnterConfirm: true,
      actions: [{ label: isDry ? "Понятно" : "Готово", cls: "btn-primary", primary: true }],
    });

    if (!isDry && payload.deleted_count > 0) {
      // Refresh results seamlessly
      setTimeout(() => startScan(), 120);
    }
  };

  window.__scOnError = (msg) => {
    state.busy = false;
    state.busyMode = null;
    renderAllActive();
    openSheet({
      title: "Произошла ошибка",
      bodyHtml: `<p>${esc(msg)}</p>`,
      icon: "alert",
      iconKind: "danger",
      allowEnterConfirm: true,
      actions: [{ label: "Закрыть", cls: "btn-primary", primary: true }],
    });
  };

  // Expose helper for automated visual verification / theme testing
  window.__scDebug = {
    setView,
    openSettings,
    closeSettings,
    setTheme: (t) => persistSettings({ theme: t }),
    setAccent: (a) => persistSettings({ accent: a }),
    selectFirstAndInspect: () => {
      const vis = getVisibleFindings();
      if (vis.length > 0) {
        state.focusedPath = normPath(vis[0].path);
        state.inspectorOpen = true;
        renderAllActive();
      }
    },
    getState: () => ({ hasScanned: state.hasScanned, busy: state.busy, count: state.findings.length, view: state.view }),
  };

  // Wire DOM Events
  function bindEvents() {
    document.querySelectorAll(".sidebar .nav-item[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => setView(btn.dataset.view));
    });
    // Delegated clicks for dynamic sidebar category items & findings lists
    $("sidebarCategories").addEventListener("click", (e) => {
      const btn = e.target.closest(".nav-item[data-view]");
      if (btn) setView(btn.dataset.view);
    });
    setupDelegatedList($("findingsList"), false);
    setupDelegatedList($("gameSearchList"), true);
    setupDelegatedGameCards($("gamesList"));
    setupDelegatedGameCards($("systemGroupsList"));

    // Games view filter, expand/collapse, sort, quick pick
    document.querySelectorAll("#gamesFilterSegment .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.gamesFilter = btn.dataset.gf;
        renderGamesView();
      });
    });
    $("gamesSortSelect").addEventListener("change", (e) => {
      state.gamesSort = e.target.value;
      renderGamesView();
    });
    $("btnGamesExpandAll").addEventListener("click", () => {
      document.querySelectorAll("#gamesList .game-card").forEach((c) => {
        c.classList.add("open");
        state.expandedGames.add(c.dataset.groupKey);
      });
    });
    $("btnGamesCollapseAll").addEventListener("click", () => {
      state.expandedGames.clear();
      document.querySelectorAll("#gamesList .game-card.open, #systemGroupsList .game-card.open").forEach((c) => {
        c.classList.remove("open");
      });
    });
    $("btnGamesPickSafe").addEventListener("click", () => {
      const { games, systems } = getVisibleGameGroups();
      for (const grp of [...games, ...systems]) {
        for (const f of grp.items) {
          const k = normPath(f.path);
          if (f.selected_by_default) state.selectedPaths.add(k);
          else state.selectedPaths.delete(k);
        }
      }
      syncAllGameCardsCheckboxes();
    });
    $("btnGamesPickNone").addEventListener("click", () => {
      const { games, systems } = getVisibleGameGroups();
      for (const grp of [...games, ...systems]) {
        for (const f of grp.items) state.selectedPaths.delete(normPath(f.path));
      }
      syncAllGameCardsCheckboxes();
    });

    $("scanBtn").addEventListener("click", startScan);
    $("cancelOpBtn").addEventListener("click", () => {
      if (api()) api().cancel_operation();
    });

    $("recheckSteamBtn").addEventListener("click", async () => {
      if (!api()) return;
      const st = await api().check_environment();
      if (st) {
        state.steamRunning = !!st.steam_running;
        state.isAdmin = !!st.is_admin;
        renderEnvStatus();
        showToast(state.steamRunning ? "Steam всё ещё запущен" : "Steam закрыт — можно очищать");
      }
    });

    $("adminStatusPill").addEventListener("click", () => {
      if (!state.isAdmin) requestElevation();
    });
    $("categoryElevateBtn").addEventListener("click", requestElevation);

    const onSteamDumpsToggle = async (checked) => {
      await persistSettings({ steam_crashdumps_only: !!checked });
      applyGlobalFilters();
      $("steamDumpsOnlyToggle").checked = !!checked;
      $("optSteamDumpsOnly").checked = !!checked;
      renderAllActive();
      showToast(checked ? "Показаны только Steam-дампы" : "Показаны все дампы CrashDumps");
    };
    $("steamDumpsOnlyToggle").addEventListener("change", (e) => onSteamDumpsToggle(e.target.checked));

    $("themeToggleBtn").addEventListener("click", () => {
      const next = resolvedTheme() === "dark" ? "light" : "dark";
      persistSettings({ theme: next });
    });

    $("inspectorToggleBtn").addEventListener("click", () => {
      state.inspectorOpen = !state.inspectorOpen;
      renderInspector();
      renderTopbar();
    });
    $("closeInspectorBtn").addEventListener("click", () => {
      state.inspectorOpen = false;
      renderInspector();
      renderTopbar();
    });

    // Overview buttons
    $("smartCleanBtn").addEventListener("click", () => {
      const safe = state.findings.filter((f) => f.selected_by_default);
      confirmDelete(safe, { permanent: false });
    });
    $("reviewAllBtn").addEventListener("click", () => setView("all"));
    $("changeSteamPathLink").addEventListener("click", openSettings);

    // Filter input (debounced + rAF for silky typing)
    const filterInput = $("filterInput");
    filterInput.addEventListener("input", () => {
      state.filterText = filterInput.value;
      $("clearFilterBtn").classList.toggle("hidden", !state.filterText);
      if (state.filterTimer) clearTimeout(state.filterTimer);
      state.filterTimer = setTimeout(() => {
        state.filterTimer = 0;
        requestAnimationFrame(() => {
          if (state.view === "games") renderGamesView();
          else renderFindings();
        });
      }, 55);
    });
    $("clearFilterBtn").addEventListener("click", () => {
      filterInput.value = "";
      state.filterText = "";
      $("clearFilterBtn").classList.add("hidden");
      if (state.view === "games") renderGamesView();
      else renderFindings();
      filterInput.focus();
    });

    // Confidence segment
    document.querySelectorAll("#confSegment .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.confFilter = btn.dataset.conf;
        renderFindings();
      });
    });

    // Selection buttons (in-place O(1) DOM class updates, no full rebuild!)
    $("btnPickSafe").addEventListener("click", () => {
      for (const f of getVisibleFindings()) {
        const k = normPath(f.path);
        if (f.selected_by_default) state.selectedPaths.add(k);
        else state.selectedPaths.delete(k);
      }
      syncVisibleCheckboxes($("findingsList"), state.selectedPaths);
    });
    $("btnPickAll").addEventListener("click", () => {
      for (const f of getVisibleFindings()) state.selectedPaths.add(normPath(f.path));
      syncVisibleCheckboxes($("findingsList"), state.selectedPaths);
    });
    $("btnPickNone").addEventListener("click", () => {
      for (const f of getVisibleFindings()) state.selectedPaths.delete(normPath(f.path));
      syncVisibleCheckboxes($("findingsList"), state.selectedPaths);
    });
    $("headerCheckBtn").addEventListener("click", () => {
      const vis = getVisibleFindings();
      const allChecked = vis.length > 0 && vis.every((f) => state.selectedPaths.has(normPath(f.path)));
      for (const f of vis) {
        const k = normPath(f.path);
        if (allChecked) state.selectedPaths.delete(k);
        else state.selectedPaths.add(k);
      }
      syncVisibleCheckboxes($("findingsList"), state.selectedPaths);
    });

    // Sort select & column headers
    $("sortSelect").addEventListener("change", (e) => {
      const [k, d] = e.target.value.split("_");
      state.sortKey = k;
      state.sortDir = d;
      renderFindings();
    });
    document.querySelectorAll(".table-head .th-sort").forEach((th) => {
      th.addEventListener("click", () => {
        const k = th.dataset.sort;
        if (state.sortKey === k) {
          state.sortDir = state.sortDir === "desc" ? "asc" : "desc";
        } else {
          state.sortKey = k;
          state.sortDir = k === "size" ? "desc" : "asc";
        }
        renderFindings();
      });
    });

    // Dock actions
    $("permanentToggle").addEventListener("change", (e) => {
      state.permanentDelete = !!e.target.checked;
      renderDock();
    });
    $("deleteBtn").addEventListener("click", () => {
      const isSearch = state.view === "search";
      const pool = isSearch ? state.searchResults : state.findings;
      const selSet = isSearch ? state.searchSelected : state.selectedPaths;
      const targets = pool.filter((f) => selSet.has(normPath(f.path)));
      confirmDelete(targets, { dryRun: false, permanent: state.permanentDelete });
    });
    $("dryRunBtn").addEventListener("click", () => {
      const isSearch = state.view === "search";
      const pool = isSearch ? state.searchResults : state.findings;
      const selSet = isSearch ? state.searchSelected : state.selectedPaths;
      const targets = pool.filter((f) => selSet.has(normPath(f.path)));
      confirmDelete(targets, { dryRun: true, permanent: state.permanentDelete });
    });
    $("exportBtn").addEventListener("click", async () => {
      if (!api()) return;
      const isSearch = state.view === "search";
      const selList = Array.from(isSearch ? state.searchSelected : state.selectedPaths);
      const res = await api().export_report(selList, isSearch ? "search" : "main");
      if (res && res.saved) showToast(`Отчёт сохранён: ${res.name}`);
      else if (res && res.error) showToast(res.error);
    });

    // Deep Game Search
    $("gameSearchForm").addEventListener("submit", (e) => {
      e.preventDefault();
      runDeepGameSearch($("gameQueryInput").value);
    });
    $("btnSearchPickAll").addEventListener("click", () => {
      for (const f of state.searchResults) state.searchSelected.add(normPath(f.path));
      syncVisibleCheckboxes($("gameSearchList"), state.searchSelected);
    });
    $("btnSearchPickNone").addEventListener("click", () => {
      state.searchSelected.clear();
      syncVisibleCheckboxes($("gameSearchList"), state.searchSelected);
    });

    // Exclusions
    $("addExclusionBtn").addEventListener("click", async () => {
      if (!api()) return;
      const folder = await api().browse_folder("Выберите папку для исключения");
      if (folder) addExclusion(folder);
    });
    $("clearExclusionsBtn").addEventListener("click", () => {
      openSheet({
        title: "Очистить все исключения?",
        bodyHtml: `<p>Все пути (${state.settings.exclusions.length}) снова будут участвовать в сканировании.</p>`,
        icon: "shield",
        iconKind: "warn",
        actions: [
          { label: "Отмена", cls: "btn-secondary" },
          {
            label: "Очистить",
            cls: "btn-primary",
            onClick: async () => {
              await persistSettings({ exclusions: [] });
              renderAllActive();
              showToast("Список исключений очищен");
            },
          },
        ],
      });
    });

    // History
    $("openLogsDirBtn").addEventListener("click", () => api() && api().open_data_folder(false));
    $("openBackupsBtn").addEventListener("click", () => api() && api().open_data_folder(true));

    // Settings sheet
    $("openSettingsBtn").addEventListener("click", openSettings);
    $("closeSettingsBtn").addEventListener("click", closeSettings);
    $("settingsDoneBtn").addEventListener("click", closeSettings);
    $("settingsBackdrop").addEventListener("click", (e) => {
      if (e.target === $("settingsBackdrop")) closeSettings();
    });
    $("sheetBackdrop").addEventListener("click", (e) => {
      if (e.target === $("sheetBackdrop")) closeSheet();
    });

    document.querySelectorAll("#themeSegment .seg-btn").forEach((b) => {
      b.addEventListener("click", () => persistSettings({ theme: b.dataset.themeVal }));
    });
    document.querySelectorAll("#accentSwatches .swatch").forEach((s) => {
      s.addEventListener("click", () => persistSettings({ accent: s.dataset.accentVal }));
    });

    $("settingsSteamPath").addEventListener("change", (e) => {
      persistSettings({ steam_path: e.target.value.trim() });
    });
    $("settingsBrowseSteamBtn").addEventListener("click", async () => {
      if (!api()) return;
      const chosen = await api().browse_folder("Выберите корневую папку Steam");
      if (chosen) {
        $("settingsSteamPath").value = chosen;
        await persistSettings({ steam_path: chosen });
        showToast("Путь к Steam обновлён");
      }
    });
    $("settingsAutoSteamBtn").addEventListener("click", async () => {
      $("settingsSteamPath").value = "";
      await persistSettings({ steam_path: "" });
      showToast("Используется автоопределение Steam");
    });

    const toggleMap = [
      ["optSteamCache", "include_steam_cache"],
      ["optUserdata", "include_userdata"],
      ["optProfile", "include_profile"],
      ["optGpuCache", "include_gpu_cache"],
      ["optCrashdumps", "include_crashdumps"],
      ["optLaunchers", "include_launchers"],
      ["optAnticheats", "include_anticheats"],
      ["optRegistry", "include_registry"],
      ["optAutoScan", "auto_scan"],
      ["optBackupReg", "backup_registry"],
    ];
    for (const [elId, key] of toggleMap) {
      $(elId).addEventListener("change", (e) => {
        persistSettings({ [key]: !!e.target.checked });
      });
    }
    $("optSteamDumpsOnly").addEventListener("change", (e) => onSteamDumpsToggle(e.target.checked));
    $("settingsOpenDataBtn").addEventListener("click", () => api() && api().open_data_folder(false));

    // Global macOS-style Keyboard Shortcuts
    window.addEventListener("keydown", (e) => {
      const inInput = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName);
      if (e.ctrlKey && e.key.toLowerCase() === "f") {
        e.preventDefault();
        if (state.view === "overview") setView("all");
        if (state.view === "all" || state.view === "games" || state.view.startsWith("cat:")) {
          $("filterInput").focus();
          $("filterInput").select();
        } else if (state.view === "search") {
          $("gameQueryInput").focus();
        }
      } else if ((e.ctrlKey && e.key.toLowerCase() === "r") || e.key === "F5") {
        e.preventDefault();
        if (!state.busy) startScan();
      } else if (e.ctrlKey && e.key === ",") {
        e.preventDefault();
        openSettings();
      } else if (e.ctrlKey && e.key.toLowerCase() === "i") {
        e.preventDefault();
        state.inspectorOpen = !state.inspectorOpen;
        renderInspector();
        renderTopbar();
      } else if (e.key === "Escape") {
        if (!$("settingsBackdrop").classList.contains("hidden")) {
          closeSettings();
        } else if (!$("sheetBackdrop").classList.contains("hidden")) {
          closeSheet();
        } else if (state.inspectorOpen) {
          state.inspectorOpen = false;
          renderInspector();
          renderTopbar();
        }
      } else if (e.ctrlKey && e.key.toLowerCase() === "a" && !inInput) {
        if (state.view === "all" || state.view.startsWith("cat:")) {
          e.preventDefault();
          for (const f of getVisibleFindings()) state.selectedPaths.add(normPath(f.path));
          syncVisibleCheckboxes($("findingsList"), state.selectedPaths);
        } else if (state.view === "games") {
          e.preventDefault();
          const { games } = getVisibleGameGroups();
          for (const g of games) {
            for (const f of g.items) state.selectedPaths.add(normPath(f.path));
          }
          syncAllGameCardsCheckboxes();
        } else if (state.view === "search" && state.searchResults.length > 0) {
          e.preventDefault();
          for (const f of state.searchResults) state.searchSelected.add(normPath(f.path));
          syncVisibleCheckboxes($("gameSearchList"), state.searchSelected);
        }
      } else if (e.key === " " && !inInput && state.focusedPath) {
        if (state.view === "all" || state.view.startsWith("cat:")) {
          e.preventDefault();
          const row = $("findingsList").querySelector(".finding-row.focused");
          if (row) {
            toggleRowSelection(row, state.focusedPath, state.selectedPaths, false);
          } else {
            if (state.selectedPaths.has(state.focusedPath)) state.selectedPaths.delete(state.focusedPath);
            else state.selectedPaths.add(state.focusedPath);
            renderDock();
          }
        } else if (state.view === "games") {
          e.preventDefault();
          const row = document.querySelector("#view-games .game-child-row.focused");
          const card = row ? row.closest(".game-card") : null;
          if (state.selectedPaths.has(state.focusedPath)) state.selectedPaths.delete(state.focusedPath);
          else state.selectedPaths.add(state.focusedPath);
          if (card) syncGameCardCheckbox(card);
          renderDock();
        }
      }
    });
  }

  async function boot() {
    hydrateStaticIcons();
    bindEvents();
    if (!api()) {
      applyAppearance(false);
      renderAllActive();
      return;
    }
    let initialScan = null;
    let scanInFlight = false;
    try {
      const init = await api().get_initial_state();
      if (init) {
        state.settings = init.settings || state.settings;
        state.isAdmin = !!init.is_admin;
        state.steamRunning = !!init.steam_running;
        state.systemDark = !!init.system_dark;
        state.detectedSteam = init.detected_steam || "";
        state.dataDir = init.data_dir || "";
        state.version = init.version || "1.0.0";
        state.history = init.history || state.history;
        initialScan = init.initial_scan || null;
        scanInFlight = !!init.scan_in_flight;
        if (init.icon_data_uri) {
          $("brandIcon").src = init.icon_data_uri;
        }
      }
    } catch (e) {
      console.error("Init error:", e);
    }

    applyAppearance(true);
    if (initialScan) {
      // Pre-warmed scan already completed during WebView2 init — instant first frame!
      window.__scOnScanDone(initialScan);
    } else if (scanInFlight) {
      state.busy = true;
      state.busyMode = "scan";
      $("activityText").textContent = "Сканирование библиотек Steam…";
      renderAllActive();
    } else {
      renderAllActive();
      if (state.settings.auto_scan) {
        startScan();
      }
    }
  }

  if (window.pywebview && window.pywebview.api) {
    boot();
  } else {
    window.addEventListener("pywebviewready", boot, { once: true });
  }
})();
