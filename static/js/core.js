// ============================================================
// ===== Global State (Shared) =====
// ============================================================
window.AxiomMedia = window.AxiomMedia || {};

const AxiomMedia = window.AxiomMedia;

AxiomMedia.currentFilters = { region: 'usa' };

// ⭐ State مشترک
AxiomMedia.isLoading = false;
AxiomMedia.currentMediaType = 'videos';

// ⭐ تشخیص iframe
AxiomMedia.isMainFrame = !!document.getElementById('mediaGrid');
AxiomMedia.isSidebarFrame = !!document.getElementById('sidebar');
AxiomMedia.isFooterFrame = !!document.querySelector('.footer-container');
AxiomMedia.isBackbarFrame = !!document.getElementById('backbarStarsBtn');

// ⭐ API_BASE به صورت getter — همیشه به‌روزه
Object.defineProperty(AxiomMedia, 'API_BASE', {
    get() {
        return this.currentMediaType === 'pictures' ? '/api/pictures' : '/api/videos';
    },
    configurable: true
});

// ⭐ Element References
AxiomMedia.el = {
    mediaGrid: document.getElementById('mediaGrid'),
    loading: document.getElementById('loading'),
    searchBox: document.getElementById('searchBox'),
    categoryFilters: document.getElementById('categoryFilters'),
    typeFilters: document.getElementById('typeFilters'),
    channelFilters: document.getElementById('channelFilters'),
    regionFilters: document.getElementById('regionFilters'),
    clearFilters: document.getElementById('clearFilters'),
    mediaModal: document.getElementById('mediaModal'),
    mediaDisplay: document.getElementById('mediaDisplay'),
    mediaInfo: document.getElementById('mediaInfo'),
    closeModal: document.getElementById('closeModal'),
    modalOverlay: document.getElementById('modalOverlay'),
    ageSlider: document.getElementById('ageSlider'),
    ageSliderValue: document.getElementById('ageSliderValue'),
    starsPanel: document.getElementById('starsPanel'),
    starsPanelClose: document.getElementById('starsPanelClose'),
    starsPanelContent: document.getElementById('starsPanelContent'),
    backbarStarsBtn: document.getElementById('backbarStarsBtn'),
    backbarResetBtn: document.getElementById('backbarResetBtn')
};

// ⭐ AGE_GROUPS
AxiomMedia.AGE_GROUPS = [
    { value: '',             label: 'Off' },
    { value: 'child',        label: 'Child' },
    { value: 'teen',         label: 'Teen' },
    { value: 'young adult',  label: 'Young Adult' },
    { value: 'adult',        label: 'Adult' },
    { value: 'elder',        label: 'Elder' }
];

// ============================================================
// ===== SVG Icons =====
// ============================================================
AxiomMedia.ICONS = {
    folder: '<svg class="filter-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>',
    star: '<svg class="filter-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
    user: '<svg class="filter-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>',
    globe: '<svg class="filter-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
    pin: '<svg class="filter-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>',
    diamond: '<svg class="filter-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 3h12l4 6-10 13L2 9z"/><path d="M11 3L8 9l4 13 4-13-3-6"/><path d="M2 9h20"/></svg>',
    video: '<svg class="filter-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/></svg>',
    image: '<svg class="filter-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>',
    size: '<svg class="filter-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="2" width="20" height="20" rx="2.18"/><line x1="8" y1="2" x2="8" y2="22"/><line x1="16" y1="2" x2="16" y2="22"/><line x1="2" y1="8" x2="22" y2="8"/><line x1="2" y1="16" x2="22" y2="16"/></svg>'
};

// ============================================================
// ===== Communication =====
// ============================================================
AxiomMedia.axiomChannel = null;
try { AxiomMedia.axiomChannel = new BroadcastChannel('axiom-media'); } catch (e) {}

AxiomMedia.broadcastFilters = function() {
    if (!AxiomMedia.isSidebarFrame && !AxiomMedia.isFooterFrame) return;
    const message = {
        type: 'axiom:filterChange',
        filters: { ...AxiomMedia.currentFilters },
        ts: Date.now()
    };
    if (window.parent !== window) window.parent.postMessage(message, '*');
    if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
    try { localStorage.setItem('axiom:filterChange', JSON.stringify(message)); } catch (e) {}
};

AxiomMedia.broadcastSearch = function(searchValue) {
    if (!AxiomMedia.isFooterFrame) return;
    const message = { type: 'axiom:searchChange', search: searchValue, ts: Date.now() };
    if (window.parent !== window) window.parent.postMessage(message, '*');
    if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
    try { localStorage.setItem('axiom:searchChange', JSON.stringify(message)); } catch (e) {}
};

AxiomMedia.broadcastToggleStars = function(open) {
    if (!AxiomMedia.isBackbarFrame) return;
    const message = { type: 'axiom:toggleStars', open: open, ts: Date.now() };
    if (window.parent !== window) window.parent.postMessage(message, '*');
    if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
    try { localStorage.setItem('axiom:toggleStars', JSON.stringify(message)); } catch (e) {}
};

AxiomMedia.broadcastReset = function() {
    if (!AxiomMedia.isBackbarFrame) return;
    const message = { type: 'axiom:resetFilters', ts: Date.now() };
    if (window.parent !== window) window.parent.postMessage(message, '*');
    if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
    try { localStorage.setItem('axiom:resetFilters', JSON.stringify(message)); } catch (e) {}
};

// ⭐ جدید: broadcast تغییر media type (از sidebar)
AxiomMedia.broadcastMediaTypeChange = function(mediaType) {
    if (!AxiomMedia.isSidebarFrame) return;
    const message = { type: 'axiom:changeMediaType', mediaType: mediaType, ts: Date.now() };
    if (window.parent !== window) window.parent.postMessage(message, '*');
    if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
    try { localStorage.setItem('axiom:changeMediaType', JSON.stringify(message)); } catch (e) {}
};

// ⭐ Callbacks — هر فایل می‌تونه این‌ها رو override کنه
AxiomMedia.onFilterChange = null;
AxiomMedia.onSearchChange = null;
AxiomMedia.onUpdateFilters = null;
AxiomMedia.onUpdateStars = null;
AxiomMedia.onToggleStars = null;
AxiomMedia.onClearSearch = null;
AxiomMedia.onRefresh = null;
AxiomMedia.onResetFilters = null;
// ⭐ جدید: callback برای تغییر media type در main
AxiomMedia.onMediaTypeChange = null;

// ⭐ تابع کمکی برای پاک کردن UI فیلترها (Sidebar)
function clearSidebarFilterUI() {
    document.querySelectorAll('.category-item, .tag-item, .star-profile-item').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.subtype-list, .sub-subtype-list').forEach(el => el.classList.remove('open'));
    document.querySelectorAll('.toggle-icon, .toggle-icon-sub').forEach(el => {
        el.textContent = '▶';
        el.classList.remove('open');
    });
    if (AxiomMedia.el.ageSlider) AxiomMedia.el.ageSlider.value = 0;
    if (AxiomMedia.el.ageSliderValue) AxiomMedia.el.ageSliderValue.textContent = 'Off';
    const regionFilters = document.getElementById('regionFilters');
    if (regionFilters) {
        regionFilters.querySelectorAll('.region-flag').forEach(f => f.classList.remove('active'));
        const usaFlag = regionFilters.querySelector('.region-flag[data-region="usa"]');
        if (usaFlag) usaFlag.classList.add('active');
    }
}

AxiomMedia.handleIncomingMessage = function(data) {
    if (!data || typeof data !== 'object' || !data.type) return;

    // ⭐ جدید: تغییر media type — در main
    if (data.type === 'axiom:changeMediaType' && data.mediaType) {
        if (AxiomMedia.isMainFrame) {
            if (data.mediaType === AxiomMedia.currentMediaType) return;
            console.log(`🔄 Media type changed: ${AxiomMedia.currentMediaType} → ${data.mediaType}`);
            AxiomMedia.currentMediaType = data.mediaType;
            AxiomMedia.currentFilters = { region: 'usa' };
            if (typeof AxiomMedia.onMediaTypeChange === 'function') {
                AxiomMedia.onMediaTypeChange(data.mediaType);
            }
        }
        return; // این پیام کار دیگه‌ای نداره
    }

    if (AxiomMedia.isMainFrame) {
        if (data.type === 'axiom:filterChange') {
            AxiomMedia.currentFilters = { ...data.filters };
            if (typeof AxiomMedia.onFilterChange === 'function') AxiomMedia.onFilterChange();
        }
        if (data.type === 'axiom:searchChange') {
            if (data.search) AxiomMedia.currentFilters.search = data.search;
            else delete AxiomMedia.currentFilters.search;
            if (typeof AxiomMedia.onSearchChange === 'function') AxiomMedia.onSearchChange();
        }
        if (data.type === 'axiom:refresh') {
            if (typeof AxiomMedia.onRefresh === 'function') AxiomMedia.onRefresh();
        }
        if (data.type === 'axiom:resetFilters') {
            AxiomMedia.currentFilters = { region: 'usa' };
            if (typeof AxiomMedia.onFilterChange === 'function') AxiomMedia.onFilterChange();
        }
    }

    if (AxiomMedia.isSidebarFrame) {
        if (data.type === 'axiom:updateFilters') {
            if (typeof AxiomMedia.onUpdateFilters === 'function') AxiomMedia.onUpdateFilters(data.payload);
        }
        if (data.type === 'axiom:updateStars') {
            if (typeof AxiomMedia.onUpdateStars === 'function') AxiomMedia.onUpdateStars(data.stars, data.starCounts);
        }
        if (data.type === 'axiom:toggleStars') {
            if (typeof AxiomMedia.onToggleStars === 'function') AxiomMedia.onToggleStars(data.open);
        }
        if (data.type === 'axiom:resetFilters') {
            AxiomMedia.currentFilters = { region: 'usa' };
            clearSidebarFilterUI();
        }
    }

    if (AxiomMedia.isFooterFrame) {
        if (data.type === 'axiom:clearSearch') {
            if (typeof AxiomMedia.onClearSearch === 'function') AxiomMedia.onClearSearch();
        }
        if (data.type === 'axiom:resetFilters') {
            if (typeof AxiomMedia.onClearSearch === 'function') AxiomMedia.onClearSearch();
        }
    }

    if (AxiomMedia.isBackbarFrame) {
        if (data.type === 'axiom:resetFilters') {
            const resetBtn = document.getElementById('backbarResetBtn');
            if (resetBtn) {
                resetBtn.classList.add('spinning');
                setTimeout(() => resetBtn.classList.remove('spinning'), 500);
            }
        }
    }
};

if (AxiomMedia.axiomChannel) {
    AxiomMedia.axiomChannel.onmessage = (e) => AxiomMedia.handleIncomingMessage(e.data);
}
window.addEventListener('message', (e) => AxiomMedia.handleIncomingMessage(e.data));
window.addEventListener('storage', (e) => {
    if (!e.key || !e.key.startsWith('axiom:')) return;
    try { AxiomMedia.handleIncomingMessage(JSON.parse(e.newValue)); } catch (err) {}
});

console.log('✅ Axiom Core loaded');