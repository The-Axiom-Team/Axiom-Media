// axiom-footer.js - Axiom Media Footer (Search Box only)

if (!AxiomMedia.isFooterFrame) {
    console.log('⏭️ Not footer frame, skipping axiom-footer.js');
} else {

const el = AxiomMedia.el;

// ============================================================
// ===== Search Box =====
// ============================================================
function initSearch() {
    if (!el.searchBox) return;
    let searchTimeout;
    el.searchBox.addEventListener('input', function() {
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
            AxiomMedia.broadcastSearch(this.value || '');
        }, 500);
    });
}

// ⭐ به Core وصل کن (برای Clear Search)
AxiomMedia.onClearSearch = function() {
    if (el.searchBox) el.searchBox.value = '';
};

// ============================================================
// ===== Init =====
// ============================================================
function init() {
    initSearch();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}

console.log('✅ Axiom Footer loaded');

} // end isFooterFrame