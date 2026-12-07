// axiom-backbar.js - Axiom Media Backbar (Stars Button + Reset Button + Stars Panel)

if (!AxiomMedia.isBackbarFrame) {
    console.log('⏭️ Not backbar frame, skipping axiom-backbar.js');
} else {

const el = AxiomMedia.el;

// ============================================================
// ===== Reset Button =====
// ============================================================
function initResetButton() {
    const resetBtn = document.getElementById('backbarResetBtn');
    if (!resetBtn) return;

    resetBtn.addEventListener('click', function() {
        // ⭐ افکت چرخش آیکون
        this.classList.add('spinning');
        setTimeout(() => this.classList.remove('spinning'), 500);

        // ⭐ پاک کردن filters و broadcast
        AxiomMedia.currentFilters = {};
        broadcastReset();
    });
}

// ⭐ ارسال پیام reset به همه فریم‌ها
function broadcastReset() {
    const message = {
        type: 'axiom:resetFilters',
        ts: Date.now()
    };
    // داخل broadcastReset یا جایی که reset انجام می‌شه
    const favBtn = document.getElementById('backbarFavoritesBtn');
    const watchBtn = document.getElementById('backbarWatchLaterBtn');
    favBtn?.classList.remove('active');
    watchBtn?.classList.remove('active');
    if (window.parent !== window) window.parent.postMessage(message, '*');
    if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
    try { localStorage.setItem('axiom:resetFilters', JSON.stringify(message)); } catch (e) {}
}

// ============================================================
// ===== Stars Toggle Button =====
// ============================================================
function toggleStarsPanel(forceOpen) {
    const btn = el.backbarStarsBtn;
    if (!btn) return false;

    let isOpen;
    if (forceOpen === undefined) {
        isOpen = !btn.classList.contains('open');
    } else {
        isOpen = !!forceOpen;
    }

    btn.classList.toggle('open', isOpen);
    return isOpen;
}

function initStarsToggle() {
    if (!el.backbarStarsBtn) return;

    el.backbarStarsBtn.addEventListener('click', function() {
        const isOpen = toggleStarsPanel();
        AxiomMedia.broadcastToggleStars(isOpen);
    });
}

// ⭐ از core میان
AxiomMedia.onToggleStars = function(open) {
    toggleStarsPanel(open);
};

// ============================================================
// ===== Stars Panel Content =====
// ============================================================
function loadStarsPanel(stars, starCounts) {
    if (!el.starsPanelContent) return;
    if (!stars || stars.length === 0) {
        el.starsPanelContent.innerHTML = '<div style="color:rgba(255,255,255,0.3);text-align:center;padding:20px;">No stars found</div>';
        return;
    }
    el.starsPanelContent.innerHTML = stars.map(star => {
        const count = starCounts?.[star] || 0;
        const avatarUrl = `/star_avatars/${encodeURIComponent(star)}.jpg`;
        const initial = star.charAt(0).toUpperCase();
        const isActive = AxiomMedia.currentFilters.star === star;
        return `
            <div class="star-profile-item ${isActive ? 'active' : ''}" data-star="${star}">
                <img class="star-avatar" src="${avatarUrl}" alt="${star}" 
                     onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
                <div class="star-avatar-placeholder" style="display:none;">${initial}</div>
                <div class="star-profile-info">
                    <div class="star-profile-name">${star}</div>
                    <div class="star-profile-count">${count} items</div>
                </div>
            </div>
        `;
    }).join('');

    el.starsPanelContent.querySelectorAll('.star-profile-item').forEach(item => {
        item.addEventListener('click', function() {
            const star = this.dataset.star;
            el.starsPanelContent.querySelectorAll('.star-profile-item').forEach(el2 => el2.classList.remove('active'));
            if (AxiomMedia.currentFilters.star === star) {
                delete AxiomMedia.currentFilters.star;
            } else {
                AxiomMedia.currentFilters.star = star;
                this.classList.add('active');
            }
            // ⭐ broadcast filter change
            const message = {
                type: 'axiom:filterChange',
                filters: { ...AxiomMedia.currentFilters },
                ts: Date.now()
            };
            if (window.parent !== window) window.parent.postMessage(message, '*');
            if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
            try { localStorage.setItem('axiom:filterChange', JSON.stringify(message)); } catch (e) {}
        });
    });
}

AxiomMedia.onUpdateStars = loadStarsPanel;

// ============================================================
// ===== Stars Panel Close Button =====
// ============================================================
function initStarsPanelClose() {
    if (!el.starsPanelClose) return;
    el.starsPanelClose.addEventListener('click', () => {
        toggleStarsPanel(false);
        // ⭐ به بقیه بگو بسته شد
        const message = { type: 'axiom:starsStateChanged', open: false, ts: Date.now() };
        if (window.parent !== window) window.parent.postMessage(message, '*');
        if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
        try { localStorage.setItem('axiom:starsStateChanged', JSON.stringify(message)); } catch (e) {}
    });
}

// ============================================================
// ===== Sync with other frames =====
// ============================================================
function syncHandler(data) {
    if (!data || typeof data !== 'object') return;

    if (data.type === 'axiom:toggleStars') {
        toggleStarsPanel(data.open);
    }

    if (data.type === 'axiom:updateStars') {
        loadStarsPanel(data.stars, data.starCounts);
    }

    if (data.type === 'axiom:updateFilters' && data.payload) {
        if (data.payload.stars) {
            loadStarsPanel(data.payload.stars, data.payload.star_counts);
        }
    }

    // ⭐ اگه از جای دیگه reset اومد، دکمه رو چشمک بزن
    if (data.type === 'axiom:resetFilters') {
        const resetBtn = document.getElementById('backbarResetBtn');
        if (resetBtn) {
            resetBtn.classList.add('spinning');
            setTimeout(() => resetBtn.classList.remove('spinning'), 500);
        }
    }
}

if (AxiomMedia.axiomChannel) {
    const originalOnMessage = AxiomMedia.axiomChannel.onmessage;
    AxiomMedia.axiomChannel.onmessage = (e) => {
        if (originalOnMessage) originalOnMessage(e);
        syncHandler(e.data);
    };
}
window.addEventListener('message', (e) => syncHandler(e.data));
window.addEventListener('storage', (e) => {
    if (!e.key || !e.key.startsWith('axiom:')) return;
    try { syncHandler(JSON.parse(e.newValue)); } catch (err) {}
});

// ============================================================
// ===== Load initial stars data =====
// ============================================================
async function loadInitialStars() {
    try {
        const endpoint = AxiomMedia.currentMediaType === 'videos'
            ? '/api/videos/filters'
            : '/api/pictures/filters';
        const response = await fetch(endpoint);
        const data = await response.json();
        if (data.stars) {
            loadStarsPanel(data.stars, data.star_counts);
        }
    } catch (error) {
        console.error('❌ Backbar stars load error:', error);
    }
}

// ============================================================
// ===== Init =====
// ============================================================
function init() {
    initSpecialViewButtons();
    initStarsToggle();
    initStarsPanelClose();
    initResetButton();
    setTimeout(loadInitialStars, 150);
    console.log('✅ Axiom Backbar loaded');
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}

} 

const mediaType = '{{ media_type|default("videos") }}';
window.AxiomMedia = window.AxiomMedia || {};
window.AxiomMedia.currentMediaType = mediaType;


// ============================================================
// ===== Favorites & Watch Later Buttons =====
// ============================================================
function setSpecialView(view) {
    // view می‌تونه باشه: 'favorites' | 'watch_later' | null
    const favBtn = document.getElementById('backbarFavoritesBtn');
    const watchBtn = document.getElementById('backbarWatchLaterBtn');

    if (view === 'favorites') {
        AxiomMedia.currentFilters.view = 'favorites';
        delete AxiomMedia.currentFilters.watch_later;
        favBtn?.classList.add('active');
        watchBtn?.classList.remove('active');
    } else if (view === 'watch_later') {
        AxiomMedia.currentFilters.view = 'watch_later';
        favBtn?.classList.remove('active');
        watchBtn?.classList.add('active');
    } else {
        delete AxiomMedia.currentFilters.view;
        favBtn?.classList.remove('active');
        watchBtn?.classList.remove('active');
    }

    // broadcast به بقیه فریم‌ها
    const message = {
        type: 'axiom:filterChange',
        filters: { ...AxiomMedia.currentFilters },
        ts: Date.now()
    };
    if (window.parent !== window) window.parent.postMessage(message, '*');
    if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
    try { localStorage.setItem('axiom:filterChange', JSON.stringify(message)); } catch (e) {}
}

function initSpecialViewButtons() {
    const favBtn = document.getElementById('backbarFavoritesBtn');
    const watchBtn = document.getElementById('backbarWatchLaterBtn');

    if (favBtn) {
        favBtn.addEventListener('click', () => {
            const isActive = favBtn.classList.contains('active');
            setSpecialView(isActive ? null : 'favorites');
        });
    }

    if (watchBtn) {
        watchBtn.addEventListener('click', () => {
            const isActive = watchBtn.classList.contains('active');
            setSpecialView(isActive ? null : 'watch_later');
        });
    }
}