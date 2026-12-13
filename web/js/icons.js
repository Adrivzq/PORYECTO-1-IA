const wrap = (body) =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;

export const ICONS = {
  logo: wrap('<path d="M3 17c3.5 0 3.5-9 7-9s3.5 9 7 9 2.5-5 4-5" stroke-width="2.6"/>'),
  dice: wrap('<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><circle cx="8.5" cy="8.5" r="1" fill="currentColor"/><circle cx="15.5" cy="15.5" r="1" fill="currentColor"/><circle cx="12" cy="12" r="1" fill="currentColor"/>'),
  play: wrap('<path d="M7 4.5v15l12-7.5z" fill="currentColor"/>'),
  pause: wrap('<path d="M8 5v14M16 5v14" stroke-width="3"/>'),
  truck: wrap('<path d="M2 6.5h11v9H2zM13 9.5h4.5l3.5 3.5v2.5H13z"/><circle cx="6.5" cy="17" r="1.8" fill="var(--panel-solid)"/><circle cx="17" cy="17" r="1.8" fill="var(--panel-solid)"/>'),
  x: wrap('<path d="M6 6l12 12M18 6L6 18"/>'),
  moon: wrap('<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>'),
  sun: wrap('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M5 19l1.4-1.4M17.6 6.4L19 5"/>'),
  road: wrap('<path d="M7 21L9.5 3M17 21L14.5 3M12 5v2.5M12 11v2.5M12 17v2.5"/>'),
  scale: wrap('<path d="M12 3v18M5 21h14M5 7h14"/><path d="M5 7l-3 7a3.5 3.5 0 0 0 6 0zM19 7l-3 7a3.5 3.5 0 0 0 6 0z"/>'),
  brain: wrap('<circle cx="6" cy="6" r="2"/><circle cx="6" cy="18" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="18" cy="6" r="2"/><circle cx="18" cy="18" r="2"/><path d="M8 6.5l2.3 4M8 17.5l2.3-4M14 11l2.5-3.5M14 13l2.5 3.5"/>'),
  back: wrap('<path d="M15 5l-7 7 7 7"/>'),
  cpu: wrap('<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>'),
  net: wrap('<circle cx="5" cy="6" r="1.8"/><circle cx="5" cy="18" r="1.8"/><circle cx="12" cy="9" r="1.8"/><circle cx="12" cy="15" r="1.8"/><circle cx="19" cy="12" r="1.8"/><path d="M6.7 6.6l3.7 2M6.7 17.4l3.7-2M6.5 7l4 7.5M6.5 17l4-7.5M13.7 9.8l3.6 1.6M13.7 14.2l3.6-1.6"/>'),
  clock: wrap('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'),
  snow: wrap('<path d="M12 2v20M3.5 7l17 10M3.5 17l17-10"/>'),
  sunSmall: wrap('<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2"/>'),
  box: wrap('<path d="M3 7.5L12 3l9 4.5v9L12 21l-9-4.5zM3 7.5L12 12l9-4.5M12 12v9"/>'),
  route: wrap('<circle cx="6" cy="19" r="2"/><circle cx="18" cy="5" r="2"/><path d="M8 19h7a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h7"/>'),
};

export function hydrateIcons(root = document) {
  root.querySelectorAll("[data-ic]").forEach((el) => {
    el.innerHTML = ICONS[el.dataset.ic] || "";
  });
}
