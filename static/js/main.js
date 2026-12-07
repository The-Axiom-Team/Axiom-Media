// main.js

if (!AxiomMedia.isMainFrame) {
    console.log('⏭️ Not main frame, skipping axiom-main.js');
} else {

// ============================================================
// ===== Virtual Scroll Config =====
// ============================================================
const MAX_VISIBLE_ITEMS = 60;
const PRELOAD_BUFFER = 20;

let allItems = [];
let slotElements = [];
let slotHeights = [];
let loadedSlots = new Set();
let scrollRafId = null;
let scrollListenerAttached = false;
let avgRowHeight = 320;
let isFilling = false;
let pendingRange = null;
let slotObserver = null;

const el = AxiomMedia.el;
const ICONS = AxiomMedia.ICONS;

// ============================================================
// ===== Thumbnail Progress Panel =====
// ============================================================
const thumbProgressPanel = document.getElementById('thumbProgressPanel');
const thumbProgressBar = document.getElementById('thumbProgressBar');
const thumbProgressText = document.getElementById('thumbProgressText');
const thumbProgressCount = document.getElementById('thumbProgressCount');
const thumbProgressPercent = document.getElementById('thumbProgressPercent');

let progressHideTimeout = null;

function showThumbProgress(label, current, total) {
    if (!thumbProgressPanel) return;
    if (progressHideTimeout) {
        clearTimeout(progressHideTimeout);
        progressHideTimeout = null;
    }
    const percent = total > 0 ? Math.min(100, Math.round((current / total) * 100)) : 0;
    if (thumbProgressText) thumbProgressText.textContent = label || 'Generating thumbnails...';
    if (thumbProgressCount) thumbProgressCount.textContent = `${current} / ${total}`;
    if (thumbProgressPercent) thumbProgressPercent.textContent = `${percent}%`;
    if (thumbProgressBar) thumbProgressBar.style.width = `${percent}%`;
    thumbProgressPanel.classList.remove('done');
    thumbProgressPanel.classList.add('show');
}

function finishThumbProgress() {
    if (!thumbProgressPanel) return;
    if (thumbProgressBar) thumbProgressBar.style.width = '100%';
    if (thumbProgressPercent) thumbProgressPercent.textContent = '100%';
    thumbProgressPanel.classList.add('done');
    progressHideTimeout = setTimeout(() => {
        thumbProgressPanel.classList.remove('show');
        progressHideTimeout = setTimeout(() => {
            thumbProgressPanel.classList.remove('done');
            if (thumbProgressBar) thumbProgressBar.style.width = '0%';
            if (thumbProgressPercent) thumbProgressPercent.textContent = '0%';
            if (thumbProgressCount) thumbProgressCount.textContent = '0 / 0';
        }, 400);
    }, 900);
}

function resetThumbProgress() {
    if (!thumbProgressPanel) return;
    if (progressHideTimeout) {
        clearTimeout(progressHideTimeout);
        progressHideTimeout = null;
    }
    thumbProgressPanel.classList.remove('show', 'done');
    if (thumbProgressBar) thumbProgressBar.style.width = '0%';
    if (thumbProgressPercent) thumbProgressPercent.textContent = '0%';
    if (thumbProgressCount) thumbProgressCount.textContent = '0 / 0';
}

// ============================================================
// ===== Load Items =====
// ============================================================
let favoriteIds = new Set();
let watchLaterIds = new Set();

async function loadUserPreferences() {
    try {
        const res = await fetch('/api/user/preferences');
        const data = await res.json();
        favoriteIds = new Set((data.favorites || []).map(Number));
        watchLaterIds = new Set((data.watch_later || []).map(Number));
    } catch (e) {
        console.error('Failed to load user preferences', e);
        favoriteIds = new Set();
        watchLaterIds = new Set();
    }
}

async function loadAllItems() {
    if (AxiomMedia.isLoading) return;
    AxiomMedia.isLoading = true;
    if (el.loading) { el.loading.style.display = 'block'; el.loading.innerHTML = 'Loading...'; }

    try {
        await loadUserPreferences();

        const params = new URLSearchParams({ page: 1, per_page: 0, ...AxiomMedia.currentFilters });
        params.delete('view');

        const response = await fetch(`${AxiomMedia.API_BASE}?${params}`);
        const data = await response.json();

        let items = data.items || [];
        if (AxiomMedia.currentFilters.view === 'favorites') {
            items = items.filter(item => favoriteIds.has(Number(item.id)));
        } else if (AxiomMedia.currentFilters.view === 'watch_later') {
            items = items.filter(item => watchLaterIds.has(Number(item.id)));
        }

        renderItems(items);

        if (window.parent !== window) {
            window.parent.postMessage({ type: 'axiom:updateFilters', payload: data }, '*');
            if (data.stars) {
                window.parent.postMessage({ type: 'axiom:updateStars', stars: data.stars, starCounts: data.star_counts }, '*');
            }
        }
        if (AxiomMedia.axiomChannel) {
            AxiomMedia.axiomChannel.postMessage({ type: 'axiom:updateFilters', payload: data });
            if (data.stars) {
                AxiomMedia.axiomChannel.postMessage({ type: 'axiom:updateStars', stars: data.stars, starCounts: data.star_counts });
            }
        }

        if (el.loading) el.loading.style.display = 'none';

        if (AxiomMedia.currentMediaType === 'videos') checkAndGenerateMissingThumbnails();
        else checkAndGenerateMissingPictureThumbnails();
    } catch (error) {
        console.error('Error loading items:', error);
        if (el.loading) el.loading.innerHTML = 'Error loading items';
    } finally {
        AxiomMedia.isLoading = false;
    }
}

// ⭐ به Core وصل کن
AxiomMedia.onFilterChange = loadAllItems;
AxiomMedia.onSearchChange = loadAllItems;
AxiomMedia.onRefresh = loadAllItems;

// ============================================================
// ===== Virtual Scroll =====
// ============================================================
function renderItems(items) {
    if (!el.mediaGrid) return;

    el.mediaGrid.innerHTML = '';
    allItems = items || [];
    slotElements = [];
    slotHeights = [];
    loadedSlots.clear();

    if (slotObserver) { slotObserver.disconnect(); slotObserver = null; }

    if (allItems.length === 0) {
        el.mediaGrid.innerHTML = `
            <div style="grid-column:1/-1;text-align:center;padding:60px 20px;color:rgba(255,255,255,0.4);">
                <div style="font-size:18px;">No ${AxiomMedia.currentMediaType} found</div>
                <div style="font-size:14px;margin-top:8px;">Try adjusting your filters</div>
            </div>
        `;
        return;
    }

    allItems.forEach((item, index) => {
        const slot = document.createElement('div');
        slot.className = 'media-slot';
        slot.setAttribute('data-index', index);
        slot.style.minHeight = '320px';
        el.mediaGrid.appendChild(slot);
        slotElements.push(slot);
    });

    const initialEnd = Math.min(MAX_VISIBLE_ITEMS, allItems.length);
    for (let i = 0; i < initialEnd; i++) fillSlot(i);

    requestAnimationFrame(() => {
        measureSlots();
        attachScrollListener();
        attachIntersectionObserver();
    });
}

function attachIntersectionObserver() {
    if (!slotObserver) {
        slotObserver = new IntersectionObserver((entries) => {
            const toFill = [];
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    const idx = parseInt(entry.target.getAttribute('data-index'));
                    if (!isNaN(idx) && !loadedSlots.has(idx)) toFill.push(idx);
                }
            });
            if (toFill.length > 0) {
                toFill.forEach(idx => fillSlot(idx));
                const minIdx = Math.min(...toFill);
                const maxIdx = Math.max(...toFill);
                fillRange(
                    Math.max(0, minIdx - PRELOAD_BUFFER),
                    Math.min(allItems.length, maxIdx + PRELOAD_BUFFER)
                );
            }
        }, { root: null, rootMargin: '600px 0px', threshold: 0.01 });
    } else {
        slotObserver.disconnect();
    }
    slotElements.forEach(slot => slotObserver.observe(slot));
}

function fillRange(start, end) {
    if (isFilling) { pendingRange = { start, end }; return; }
    isFilling = true;
    start = Math.max(0, start);
    end = Math.min(allItems.length, end);
    for (let i = start; i < end; i++) {
        if (!loadedSlots.has(i)) fillSlot(i);
    }
    isFilling = false;
    if (pendingRange) {
        const p = pendingRange;
        pendingRange = null;
        fillRange(p.start, p.end);
    }
}

function unloadFarSlots(centerIndex) {
    const keepRadius = MAX_VISIBLE_ITEMS + PRELOAD_BUFFER * 2;
    loadedSlots.forEach(idx => {
        if (Math.abs(idx - centerIndex) > keepRadius) emptySlot(idx);
    });
}

function fillSlot(index) {
    if (index < 0 || index >= slotElements.length) return;
    if (loadedSlots.has(index)) return;
    const slot = slotElements[index];
    const item = allItems[index];
    if (!slot || !item) return;

    slot.innerHTML = '';
    const card = createCard(item, index);
    card.classList.add('fade-in-pending');
    slot.appendChild(card);

    requestAnimationFrame(() => {
        card.classList.remove('fade-in-pending');
    });

    loadedSlots.add(index);

    requestAnimationFrame(() => {
        const h = slot.getBoundingClientRect().height;
        if (h > 0) { slotHeights[index] = h; updateAvgHeight(); }
    });
}

function emptySlot(index) {
    if (!loadedSlots.has(index)) return;
    const slot = slotElements[index];
    if (!slot) return;
    slot.innerHTML = '';
    loadedSlots.delete(index);
}

function updateAvgHeight() {
    if (slotHeights.length === 0) return;
    let sum = 0, weightSum = 0;
    const limit = Math.min(slotHeights.length, 200);
    for (let i = 0; i < limit; i++) {
        if (slotHeights[i]) { sum += slotHeights[i]; weightSum++; }
    }
    if (weightSum > 0) avgRowHeight = sum / weightSum;
}

function measureSlots() {
    slotHeights = [];
    const maxMeasure = Math.min(slotElements.length, MAX_VISIBLE_ITEMS + 40);
    for (let i = 0; i < maxMeasure; i++) {
        const slot = slotElements[i];
        if (slot) {
            const h = slot.getBoundingClientRect().height;
            slotHeights[i] = h || 320;
        }
    }
    updateAvgHeight();
}

function attachScrollListener() {
    if (scrollListenerAttached) return;
    scrollListenerAttached = true;
    const container = document.getElementById('mainContent');
    const handler = () => {
        if (scrollRafId) return;
        scrollRafId = requestAnimationFrame(() => {
            scrollRafId = null;
            handleScroll(container);
        });
    };
    if (container) container.addEventListener('scroll', handler, { passive: true });
    window.addEventListener('scroll', handler, { passive: true });
}

function handleScroll(container) {
    if (allItems.length <= MAX_VISIBLE_ITEMS) return;
    if (!el.mediaGrid) return;

    const viewportHeight = window.innerHeight || document.documentElement.clientHeight;
    const viewportBottom = viewportHeight;
    let firstVisible = -1, lastVisible = -1;

    for (let i = 0; i < slotElements.length; i++) {
        const slot = slotElements[i];
        const rect = slot.getBoundingClientRect();
        if (rect.bottom > -PRELOAD_BUFFER && rect.top < viewportBottom + PRELOAD_BUFFER) {
            if (firstVisible === -1) firstVisible = i;
            lastVisible = i;
        }
        if (rect.top > viewportBottom + PRELOAD_BUFFER) break;
    }
    if (firstVisible === -1) return;

    const visibleCount = lastVisible - firstVisible + 1;
    const speedBonus = visibleCount < 6 ? 15 : 0;
    const newStart = Math.max(0, firstVisible - PRELOAD_BUFFER - speedBonus);
    const newEnd = Math.min(allItems.length, lastVisible + PRELOAD_BUFFER + speedBonus);

    fillRange(newStart, newEnd);
    const centerIndex = Math.floor((firstVisible + lastVisible) / 2);
    unloadFarSlots(centerIndex);

    for (let i = firstVisible; i <= lastVisible; i++) {
        if (!loadedSlots.has(i)) fillSlot(i);
    }
}

// ============================================================
// ===== Create Card =====
function createCard(item, index) {
    const card = document.createElement('div');
    card.className = 'media-card';
    card.setAttribute('data-item', item.filename);
    card.setAttribute('data-index', index);
    card.setAttribute('data-thumbnail', item.has_thumbnail ? '1' : '0');
    card.setAttribute('data-id', item.id || '');

    const isPortrait = (item.video_width && item.video_height && item.video_height > item.video_width) ||
                      (item.image_width && item.image_height && item.image_height > item.image_width);
    if (isPortrait) card.classList.add('portrait-item');

    const thumbnailWrapper = document.createElement('div');
    thumbnailWrapper.className = 'media-thumbnail-wrapper';
    const skeleton = document.createElement('div');
    skeleton.className = 'thumbnail-skeleton';
    thumbnailWrapper.appendChild(skeleton);

    let thumbnailElement;

    // ===== حالت Corrupted =====
    if (item.thumbnail_failed >= 2) {
        thumbnailElement = document.createElement('div');
        thumbnailElement.className = 'media-thumbnail placeholder corrupted';
        thumbnailElement.innerHTML = `
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" style="width:48px;height:48px;opacity:0.5;">
                <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
                <line x1="12" y1="9" x2="12" y2="13"/>
                <line x1="12" y1="17" x2="12.01" y2="17"/>
            </svg>
            <div style="margin-top:8px;font-size:12px;color:rgba(255,255,255,0.5);">Corrupted</div>
        `;
        setTimeout(() => { skeleton.style.display = 'none'; }, 100);
    }
    // ===== تامبنیل معمولی =====
    else if (item.thumbnail) {
        thumbnailElement = document.createElement('img');
        thumbnailElement.className = 'media-thumbnail';
        thumbnailElement.src = item.thumbnail;
        thumbnailElement.alt = item.filename;
        thumbnailElement.loading = 'lazy';
        const showThumb = () => {
            setTimeout(() => {
                thumbnailElement.classList.add('loaded');
                skeleton.style.display = 'none';
            }, 300);
        };
        thumbnailElement.addEventListener('load', showThumb);
        if (thumbnailElement.complete) showThumb();
    }
    // ===== Placeholder عادی =====
    else {
        thumbnailElement = document.createElement('div');
        thumbnailElement.className = 'media-thumbnail placeholder';
        thumbnailElement.innerHTML = AxiomMedia.currentMediaType === 'videos' ? ICONS.video : ICONS.image;
        setTimeout(() => { skeleton.style.display = 'none'; }, 300);
    }

    thumbnailWrapper.appendChild(thumbnailElement);

    // ===== Hover Action Buttons (Favorite + Watch Later) - فقط برای ویدیو =====
    if (AxiomMedia.currentMediaType === 'videos') {
        const hoverActions = document.createElement('div');
        hoverActions.className = 'media-hover-actions';

        const isFav = favoriteIds.has(Number(item.id));
        const isWatch = watchLaterIds.has(Number(item.id));

        hoverActions.innerHTML = `
            <button class="hover-action-btn ${isFav ? 'active' : ''}" data-action="favorite" title="علاقه‌مندی">
                <svg viewBox="0 0 24 24" fill="${isFav ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2">
                    <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>
                </svg>
            </button>
            <button class="hover-action-btn ${isWatch ? 'active' : ''}" data-action="watchlater" title="بعداً ببین">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"/>
                    <polyline points="12 6 12 12 16 14"/>
                </svg>
            </button>
        `;

        hoverActions.addEventListener('click', (e) => {
            e.stopPropagation();
            const btn = e.target.closest('.hover-action-btn');
            if (!btn) return;

            const action = btn.dataset.action;
            const endpoint = action === 'favorite'
                ? '/api/user/favorites/toggle'
                : '/api/user/watch_later/toggle';

            fetch(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ video_id: item.id })
            })
            .then(r => r.json())
            .then(data => {
                if (data.status === 'ok') {
                    if (action === 'favorite') {
                        if (data.added) {
                            favoriteIds.add(Number(item.id));
                            btn.classList.add('active');
                            btn.querySelector('svg').setAttribute('fill', 'currentColor');
                        } else {
                            favoriteIds.delete(Number(item.id));
                            btn.classList.remove('active');
                            btn.querySelector('svg').setAttribute('fill', 'none');
                        }
                    } else {
                        if (data.added) {
                            watchLaterIds.add(Number(item.id));
                            btn.classList.add('active');
                        } else {
                            watchLaterIds.delete(Number(item.id));
                            btn.classList.remove('active');
                        }
                    }
                }
            })
            .catch(console.error);
        });

        thumbnailWrapper.appendChild(hoverActions);
    }

    // ===== Meta Info =====
    let metaHtml = `<span>${ICONS.size}${item.size_str}</span>`;
    if (item.age_group) metaHtml += `<span class="age-badge">${item.age_group}</span>`;
    if (item.language && item.language !== 'english') metaHtml += `<span class="language-badge">${ICONS.globe}${item.language}</span>`;
    if (item.channel) metaHtml += `<span class="channel-badge">${ICONS.folder}${item.channel}</span>`;
    if (item.category_type) metaHtml += `<span class="type-badge">${item.category_type}</span>`;
    if (item.category_subtype) metaHtml += `<span class="subtype-badge">${item.category_subtype}</span>`;
    if (item.category_sub_subtype) metaHtml += `<span class="sub-subtype-badge">${item.category_sub_subtype}</span>`;
    if (item.video_width) metaHtml += `<span>${ICONS.size}${item.video_width}×${item.video_height}</span>`;
    if (item.image_width) metaHtml += `<span>${ICONS.size}${item.image_width}×${item.image_height}</span>`;
    if (item.star) metaHtml += `<span class="star-badge">${ICONS.star}${item.star}</span>`;
    if (item.source_label) metaHtml += `<span class="source-badge">${item.source_label}</span>`;

    let duplicateBadge = '';
    if (item.is_duplicate) {
        const dupInfo = item.duplicate_info || '';
        duplicateBadge = `
            <div class="duplicate-badge" data-tooltip="Duplicate: ${dupInfo}">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"/>
                    <line x1="12" y1="8" x2="12" y2="12"/>
                    <line x1="12" y1="16" x2="12.01" y2="16"/>
                </svg>
            </div>
        `;
    }

    const actionsMenu = `
        <div class="media-card-actions">
            <button class="action-btn menu-btn" data-id="${item.id}" data-filename="${item.filename}" title="Actions">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="1"/>
                    <circle cx="19" cy="12" r="1"/>
                    <circle cx="5" cy="12" r="1"/>
                </svg>
            </button>
            <div class="action-dropdown" id="dropdown-${item.id}">
                <div class="action-dropdown-item transfer" data-action="transfer" data-id="${item.id}" data-filename="${item.filename}">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M21 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h6"/>
                        <polyline points="16 3 21 3 21 8"/>
                        <line x1="10" y1="14" x2="21" y2="3"/>
                    </svg>
                    Transfer
                </div>
                <div class="action-dropdown-item delete" data-action="delete" data-id="${item.id}" data-filename="${item.filename}">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <polyline points="3 6 5 6 21 6"/>
                        <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
                        <line x1="10" y1="11" x2="10" y2="17"/>
                        <line x1="14" y1="11" x2="14" y2="17"/>
                    </svg>
                    Delete
                </div>
            </div>
        </div>
    `;

    card.innerHTML = `${duplicateBadge}${actionsMenu}`;
    card.appendChild(thumbnailWrapper);

    const infoDiv = document.createElement('div');
    infoDiv.className = 'media-card-info';
    infoDiv.innerHTML = `
        <div class="media-title" title="${item.filename}">${item.filename}</div>
        <div class="media-meta">${metaHtml}</div>
    `;
    card.appendChild(infoDiv);

    // ===== Menu Button Events =====
    const menuBtn = card.querySelector('.menu-btn');
    const dropdown = card.querySelector('.action-dropdown');
    if (menuBtn && dropdown) {
        menuBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            document.querySelectorAll('.action-dropdown.show').forEach(el2 => {
                if (el2 !== dropdown) el2.classList.remove('show');
            });
            dropdown.classList.toggle('show');
        });
        dropdown.addEventListener('click', (e) => e.stopPropagation());

        const transferBtn = card.querySelector('.action-dropdown-item.transfer');
        if (transferBtn) transferBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            openTransferModal(this.dataset.id, this.dataset.filename);
            dropdown.classList.remove('show');
        });

        const deleteBtn = card.querySelector('.action-dropdown-item.delete');
        if (deleteBtn) deleteBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            deleteItem(this.dataset.id, this.dataset.filename);
            dropdown.classList.remove('show');
        });
    }

    card.addEventListener('click', () => playItem(item));
    return card;
}

// ============================================================
// ===== Delete =====
// ============================================================
function deleteItem(id, filename) {
    if (!id) return;
    if (!confirm(`Delete "${filename}"?`)) return;
    fetch(`/api/delete_item/${id}?media_type=${AxiomMedia.currentMediaType}`, { method: 'DELETE' })
        .then(r => r.json())
        .then(data => {
            if (data.status === 'ok') loadAllItems();
            else alert('Failed: ' + data.message);
        })
        .catch(() => alert('Error deleting item'));
}

// ============================================================
// ===== Transfer Modal =====
// ============================================================
let transferModal = null;
let transferItemId = null;
let transferItemFilename = '';
let selectedFolder = '';

function initTransferModal() {
    transferModal = document.createElement('div');
    transferModal.className = 'transfer-modal';
    transferModal.innerHTML = `
        <div class="transfer-modal-content">
            <div class="transfer-modal-header">
                <h3>Transfer to Folder</h3>
                <button class="transfer-modal-close">&times;</button>
            </div>
            <div class="transfer-modal-body">
                <div class="transfer-search">
                    <input type="text" placeholder="Search folders..." class="transfer-search-input">
                </div>
                <div class="transfer-folder-list"></div>
            </div>
            <div class="transfer-modal-footer">
                <button class="transfer-cancel-btn">Cancel</button>
                <button class="transfer-confirm-btn" disabled>Transfer</button>
            </div>
        </div>
    `;
    document.body.appendChild(transferModal);

    transferModal.querySelector('.transfer-modal-close').addEventListener('click', closeTransferModal);
    transferModal.querySelector('.transfer-cancel-btn').addEventListener('click', closeTransferModal);
    transferModal.querySelector('.transfer-confirm-btn').addEventListener('click', function() {
        if (transferItemId && selectedFolder !== null && selectedFolder !== undefined) {
            confirmTransfer(transferItemId, transferItemFilename, selectedFolder);
        }
    });
    transferModal.querySelector('.transfer-search-input').addEventListener('input', function() {
        const searchTerm = this.value.toLowerCase();
        transferModal.querySelectorAll('.transfer-folder-item').forEach(item => {
            const folderName = item.querySelector('.folder-name')?.textContent.toLowerCase() || '';
            if (folderName.includes(searchTerm)) {
                item.style.display = '';
                let parent = item.parentElement;
                while (parent && parent.classList.contains('folder-children')) {
                    parent.style.display = 'block';
                    const parentItem = parent.previousElementSibling;
                    if (parentItem) {
                        const toggle = parentItem.querySelector('.folder-toggle');
                        if (toggle) toggle.textContent = '▼';
                    }
                    parent = parent.parentElement;
                }
            } else {
                item.style.display = 'none';
            }
        });
    });
    transferModal.addEventListener('click', function(e) {
        if (e.target === transferModal) closeTransferModal();
    });
}

function openTransferModal(id, filename) {
    transferItemId = id;
    transferItemFilename = filename;
    selectedFolder = '';
    if (!transferModal) return;
    transferModal.classList.add('show');
    loadFolderStructure();
    const confirmBtn = transferModal.querySelector('.transfer-confirm-btn');
    if (confirmBtn) confirmBtn.disabled = true;
}

function closeTransferModal() {
    if (!transferModal) return;
    transferModal.classList.remove('show');
    transferItemId = null;
    transferItemFilename = '';
    selectedFolder = '';
}

function loadFolderStructure() {
    if (!transferModal) return;
    const folderList = transferModal.querySelector('.transfer-folder-list');
    folderList.innerHTML = '<div style="padding: 20px; text-align: center;">Loading folders...</div>';
    fetch(`/api/get_folder_structure/${AxiomMedia.currentMediaType}`)
        .then(r => r.json())
        .then(data => {
            if (data.status === 'ok') {
                folderList.innerHTML = '';
                renderFolderTree(data.folders, folderList);
            } else {
                folderList.innerHTML = '<div style="padding:20px;text-align:center;color:red;">Error</div>';
            }
        })
        .catch(() => {
            folderList.innerHTML = '<div style="padding:20px;text-align:center;color:red;">Error</div>';
        });
}

function renderFolderTree(folders, container, level = 0) {
    if (level === 0) {
        const rootItem = document.createElement('div');
        rootItem.className = 'transfer-folder-item root';
        rootItem.dataset.path = '';
        rootItem.innerHTML = `
            <span class="folder-toggle hidden">▶</span>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
            </svg>
            <span class="folder-name">Root</span>
        `;
        rootItem.addEventListener('click', function() { selectFolder('', this); });
        container.appendChild(rootItem);
    }
    folders.forEach(folder => {
        const item = document.createElement('div');
        item.className = 'transfer-folder-item';
        item.style.paddingLeft = `${(level + 1) * 20}px`;
        item.dataset.path = folder.path;
        const hasChildren = folder.children && folder.children.length > 0;
        item.innerHTML = `
            <span class="folder-toggle ${hasChildren ? '' : 'hidden'}">▶</span>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
            </svg>
            <span class="folder-name">${folder.name}</span>
        `;
        item.addEventListener('click', function(e) {
            e.stopPropagation();
            selectFolder(folder.path, this);
            if (hasChildren) {
                const toggle = this.querySelector('.folder-toggle');
                const childrenContainer = this.nextElementSibling;
                if (childrenContainer && childrenContainer.classList.contains('folder-children')) {
                    const isOpen = childrenContainer.style.display === 'block';
                    childrenContainer.style.display = isOpen ? 'none' : 'block';
                    toggle.textContent = isOpen ? '▶' : '▼';
                }
            }
        });
        container.appendChild(item);
        if (hasChildren) {
            const childrenContainer = document.createElement('div');
            childrenContainer.className = 'folder-children';
            childrenContainer.style.display = 'none';
            container.appendChild(childrenContainer);
            renderFolderTree(folder.children, childrenContainer, level + 1);
        }
    });
}

function selectFolder(path, element) {
    selectedFolder = path;
    transferModal.querySelectorAll('.transfer-folder-item').forEach(el => el.classList.remove('active'));
    element.classList.add('active');
    const confirmBtn = transferModal.querySelector('.transfer-confirm-btn');
    if (confirmBtn) confirmBtn.disabled = false;
}

function confirmTransfer(id, filename, targetFolder) {
    fetch(`/api/transfer_item/${id}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_folder: targetFolder, media_type: AxiomMedia.currentMediaType })
    })
    .then(r => r.json())
    .then(data => {
        if (data.status === 'ok') {
            closeTransferModal();
            loadAllItems();
        } else {
            alert('Failed: ' + data.message);
        }
    })
    .catch(() => alert('Error transferring item'));
}

// ============================================================
// ===== Modal =====
// ============================================================
function playItem(item) {
    if (!el.mediaModal) return;
    const isVideo = AxiomMedia.currentMediaType === 'videos';
    const url = isVideo ? item.video_url : item.image_url;

    if (isVideo) {
        el.mediaDisplay.innerHTML = `<video id="mediaPlayer" controls playsinline autoplay><source src="${url}" type="video/mp4"></video>`;
    } else {
        el.mediaDisplay.innerHTML = `<img id="mediaPlayer" src="${url}" alt="${item.filename}" style="max-width:100%;max-height:70vh;border-radius:12px;">`;
    }

    let infoHtml = `<h3>${item.filename}</h3><p>${ICONS.size} ${item.size_str}`;
    if (item.star) infoHtml += ` | ${ICONS.star} ${item.star}`;
    if (item.age_group) infoHtml += ` | ${item.age_group}`;
    if (item.channel) infoHtml += ` | ${ICONS.folder} ${item.channel}`;
    if (item.category_type) infoHtml += ` | ${item.category_type}`;
    if (item.category_subtype) infoHtml += ` | ${item.category_subtype}`;
    if (item.category_sub_subtype) infoHtml += ` | ${item.category_sub_subtype}`;
    if (item.video_width) infoHtml += ` | ${ICONS.size} ${item.video_width}×${item.video_height}`;
    if (item.image_width) infoHtml += ` | ${ICONS.size} ${item.image_width}×${item.image_height}`;
    if (item.source_label) infoHtml += ` | ${item.source_label}`;
    infoHtml += `</p>`;
    el.mediaInfo.innerHTML = infoHtml;
    el.mediaModal.classList.add('show');
}

function closeMediaModal() {
    if (!el.mediaModal) return;
    el.mediaModal.classList.remove('show');
    if (el.mediaDisplay) el.mediaDisplay.innerHTML = '';
    if (el.mediaInfo) el.mediaInfo.innerHTML = '';
}

// ============================================================
// ===== Thumbnail Generation =====
// ============================================================
async function checkAndGenerateMissingThumbnails() {
    try {
        const response = await fetch('/api/videos/missing-thumbnails');
        const data = await response.json();
        if (data.count === 0) return;

        showThumbProgress('Generating Video Images', 0, data.count);

        let generated = 0;
        for (const item of data.items) {
            try {
                await generateThumbnailAsync(item, 'video');
                generated++;
                showThumbProgress('Generating Video Images', generated, data.count);
                await new Promise(r => setTimeout(r, 500));
            } catch (e) {
                generated++;
                showThumbProgress('Generating Video Images', generated, data.count);
            }
        }

        finishThumbProgress();
    } catch (e) {
        resetThumbProgress();
    }
}

async function checkAndGenerateMissingPictureThumbnails() {
    try {
        const response = await fetch('/api/pictures/missing-thumbnails');
        const data = await response.json();
        if (data.count === 0) return;

        showThumbProgress('Generating picture thumbnails...', 0, data.count);

        let generated = 0;
        for (const item of data.items) {
            try {
                await generateThumbnailAsync(item, 'picture');
                generated++;
                showThumbProgress('Generating picture thumbnails...', generated, data.count);
                await new Promise(r => setTimeout(r, 500));
            } catch (e) {
                generated++;
                showThumbProgress('Generating picture thumbnails...', generated, data.count);
            }
        }

        finishThumbProgress();
    } catch (e) {
        resetThumbProgress();
    }
}

function generateThumbnailAsync(item, type) {
    return new Promise((resolve, reject) => {
        const apiBase = type === 'video' ? '/api/videos' : '/api/pictures';
        const url = type === 'video' ? item.video_url : item.image_url;
        const tempElement = document.createElement(type === 'video' ? 'video' : 'img');
        tempElement.src = url;
        tempElement.crossOrigin = 'anonymous';
        if (type === 'video') {
            tempElement.muted = true;
            tempElement.preload = 'metadata';
            tempElement.setAttribute('playsinline', '');
        }
        tempElement.style.display = 'none';
        document.body.appendChild(tempElement);

        let timeoutId;
        let resolved = false;
        const cleanup = () => { clearTimeout(timeoutId); if (tempElement.parentNode) tempElement.remove(); };
        const safeResolve = () => { if (!resolved) { resolved = true; cleanup(); resolve(); } };
        const safeReject = (err) => { if (!resolved) { resolved = true; cleanup(); reject(err); } };

        const processImage = () => {
            try {
                const canvas = document.createElement('canvas');
                let width = tempElement.videoWidth || tempElement.naturalWidth || 640;
                let height = tempElement.videoHeight || tempElement.naturalHeight || 480;
                canvas.width = width;
                canvas.height = height;
                canvas.getContext('2d').drawImage(tempElement, 0, 0, width, height);
                const thumbnailData = canvas.toDataURL('image/jpeg', 0.7).split(',')[1];

                fetch(`${apiBase}/save_thumbnail`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        item_name: item.filename,
                        thumbnail: thumbnailData,
                        width: width,
                        height: height,
                        source: item.source || 'local'
                    })
                }).then(r => r.json()).then(data => {
                    if (data.status === 'ok') {
                        const thumbnailName = item.filename.replace(/\.[^.]+$/, '.jpg');
                        if (type === 'video') {
                            item.thumbnail = item.source === 'genesys' ? `/thumbnails/genesys/${thumbnailName}` : `/thumbnails/${thumbnailName}`;
                        } else {
                            item.thumbnail = item.source === 'genesys' ? `/pictures_thumbnails/genesys/${thumbnailName}` : `/pictures_thumbnails/${thumbnailName}`;
                        }
                        item.has_thumbnail = 1;
                        const card = document.querySelector(`[data-item="${CSS.escape(item.filename)}"]`);
                        if (card) {
                            card.setAttribute('data-thumbnail', '1');
                            const wrapper = card.querySelector('.media-thumbnail-wrapper');
                            const thumbEl = wrapper?.querySelector('.media-thumbnail');
                            if (thumbEl && thumbEl.classList.contains('placeholder')) {
                                const skeleton = wrapper.querySelector('.thumbnail-skeleton');
                                const img = document.createElement('img');
                                img.className = 'media-thumbnail';
                                img.src = item.thumbnail + '?t=' + Date.now();
                                img.alt = item.filename;
                                img.loading = 'lazy';
                                if (skeleton) skeleton.style.display = 'block';
                                img.addEventListener('load', () => {
                                    setTimeout(() => {
                                        img.classList.add('loaded');
                                        if (skeleton) skeleton.style.display = 'none';
                                    }, 300);
                                });
                                thumbEl.replaceWith(img);
                            }
                        }
                    }
                    safeResolve();
                }).catch(safeReject);
            } catch (e) {
                safeReject(e);
            }
        };

        const markFailedAndFinish = () => {
            fetch('/api/videos/mark_thumbnail_failed', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ video_id: item.id })
            }).finally(() => {
                safeReject(new Error('Thumbnail generation failed'));
            });
        };

        if (type === 'video') {
            tempElement.addEventListener('loadedmetadata', function() {
                try {
                    const seekTime = tempElement.duration * 0.6;
                    tempElement.currentTime = tempElement.duration < 3 ? tempElement.duration * 0.5 : seekTime;
                } catch (e) {
                    markFailedAndFinish();
                }
            });
            tempElement.addEventListener('seeked', processImage);
            tempElement.addEventListener('error', markFailedAndFinish);
            tempElement.load();
        } else {
            tempElement.addEventListener('load', processImage);
            tempElement.addEventListener('error', markFailedAndFinish);
        }

        timeoutId = setTimeout(() => markFailedAndFinish(), 20000);
    });
}

// ============================================================
// ===== Media Type Listener =====
// ============================================================
function setupMediaTypeListener() {
    const handleChange = (msg) => {
        if (!msg || msg.type !== 'axiom:changeMediaType' || !msg.mediaType) return;
        if (msg.mediaType === AxiomMedia.currentMediaType) return;

        console.log(`🔄 Switching media type: ${AxiomMedia.currentMediaType} → ${msg.mediaType}`);

        AxiomMedia.currentMediaType = msg.mediaType;
        AxiomMedia.currentFilters = { region: 'usa' };

        // ⭐ پاک کردن grid و بارگذاری مجدد
        if (el.mediaGrid) el.mediaGrid.innerHTML = '';
        allItems = [];
        slotElements = [];
        slotHeights = [];
        loadedSlots.clear();

        // ⭐ ریست progress panel
        resetThumbProgress();

        loadAllItems();
    };

    // ⭐ پیام از iframe والد
    window.addEventListener('message', (e) => handleChange(e.data));

    // ⭐ BroadcastChannel
    if (AxiomMedia.axiomChannel) {
        // ⭐ از addEventListener استفاده کن که onmessage قبلی رو overwrite نکنه
        AxiomMedia.axiomChannel.addEventListener('message', (e) => handleChange(e.data));
    }

    // ⭐ fallback با localStorage
    window.addEventListener('storage', (e) => {
        if (e.key === 'axiom:changeMediaType' && e.newValue) {
            try { handleChange(JSON.parse(e.newValue)); } catch (err) {}
        }
    });
}

// ============================================================
// ===== Init =====
// ============================================================
function init() {
    if (el.closeModal) el.closeModal.addEventListener('click', closeMediaModal);
    if (el.modalOverlay) el.modalOverlay.addEventListener('click', closeMediaModal);
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') closeMediaModal();
    });

    document.addEventListener('click', () => {
        document.querySelectorAll('.action-dropdown.show').forEach(el2 => el2.classList.remove('show'));
    });

    document.addEventListener('visibilitychange', function() {
        if (!document.hidden) loadAllItems();
    });
    document.addEventListener('dragover', (e) => e.preventDefault());
    document.addEventListener('drop', (e) => e.preventDefault());

    setupMediaTypeListener();   // ⭐ Listener تغییر media_type
    initTransferModal();
    loadAllItems();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}

console.log('✅ Axiom Main loaded');

} // end isMainFrame