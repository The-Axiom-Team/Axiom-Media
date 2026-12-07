// sidebar.js

if (!AxiomMedia.isSidebarFrame) {
    console.log('⏭️ Not sidebar frame, skipping axiom-sidebar.js');
} else {

const el = AxiomMedia.el;
const ICONS = AxiomMedia.ICONS;

// ============================================================
// ===== Update Filters =====
// ============================================================
function updateFilters(data) {
    if (el.channelFilters) {
        if (data.channels && data.channels.length > 0) {
            el.channelFilters.innerHTML = data.channels.map(channel =>
                `<div class="blur-effect-high rain-drop-effect category-item ${AxiomMedia.currentFilters.channel === channel ? 'active' : ''}" data-type="channel" data-value="${channel}">
                    ${ICONS.folder} ${channel}
                    <span class="badge">${data.channel_counts?.[channel] || 0}</span>
                </div>`
            ).join('');
        } else {
            el.channelFilters.innerHTML = `<div style="color:rgba(255,255,255,0.3);font-size:12px;padding:8px;">No channels</div>`;
        }
    }

    if (el.categoryFilters) {
        if (data.categories && data.categories.length > 0) {
            const languages = data.languages || [];
            el.categoryFilters.innerHTML = data.categories.map(cat => {
                const isLanguage = languages.includes(cat);
                const icon = isLanguage ? ICONS.globe : ICONS.folder;
                return `<div class="blur-effect-high rain-drop-effect category-item ${AxiomMedia.currentFilters.subcategory === cat ? 'active' : ''}" data-type="subcategory" data-value="${cat}">
                    ${icon} ${cat}
                    <span class="badge">${data.category_counts?.[cat] || 0}</span>
                </div>`;
            }).join('');
        } else {
            el.categoryFilters.innerHTML = `<div style="color:rgba(255,255,255,0.3);font-size:12px;padding:8px;">No categories</div>`;
        }
    }

    if (el.typeFilters) {
        if (data.type_structure && Object.keys(data.type_structure).length > 0) {
            let html = '';
            for (const typeName in data.type_structure) {
                const subtypes = data.type_structure[typeName];
                const typeCount = data.type_counts?.[typeName]?.count || 0;
                const hasSubtypes = subtypes && Object.keys(subtypes).length > 0;
                html += '<div class="type-group">';
                html += '<div class="blur-effect-high rain-drop-effect category-item type-parent" data-type="category_type" data-value="' + typeName + '">';
                html += ICONS.folder + ' ' + typeName;
                html += '<span class="badge">' + typeCount + '</span>';
                if (hasSubtypes) html += '<span class="toggle-icon">▶</span>';
                html += '</div>';
                if (hasSubtypes) {
                    html += '<div class="subtype-list">';
                    for (const subtypeName in subtypes) {
                        const subSubtypes = subtypes[subtypeName];
                        const subtypeCount = data.type_counts?.[typeName]?.subtypes?.[subtypeName]?.count || 0;
                        const hasSubSubtypes = subSubtypes && subSubtypes.length > 0;
                        html += '<div class="subtype-group">';
                        html += '<div class="blur-effect-high rain-drop-effect category-item subtype-parent" data-type="category_subtype" data-value="' + subtypeName + '" data-parent="' + typeName + '">';
                        html += ICONS.pin + ' ' + subtypeName;
                        html += '<span class="badge">' + subtypeCount + '</span>';
                        if (hasSubSubtypes) html += '<span class="toggle-icon-sub">▶</span>';
                        html += '</div>';
                        if (hasSubSubtypes) {
                            html += '<div class="sub-subtype-list">';
                            subSubtypes.forEach(function(subSubtype) {
                                const cnt = data.type_counts?.[typeName]?.subtypes?.[subtypeName]?.sub_subtypes?.[subSubtype] || 0;
                                html += '<div class="blur-effect-high rain-drop-effect category-item sub-subtype-item" data-type="category_sub_subtype" data-value="' + subSubtype + '" data-parent="' + typeName + '" data-grandparent="' + subtypeName + '">';
                                html += ICONS.diamond + ' ' + subSubtype;
                                html += '<span class="badge">' + cnt + '</span>';
                                html += '</div>';
                            });
                            html += '</div>';
                        }
                        html += '</div>';
                    }
                    html += '</div>';
                }
                html += '</div>';
            }
            el.typeFilters.innerHTML = html;

            el.typeFilters.querySelectorAll('.type-parent').forEach(function(parent) {
                parent.addEventListener('click', function(e) {
                    if (e.target.classList.contains('toggle-icon')) return;
                    const list = this.nextElementSibling;
                    if (list && list.classList.contains('subtype-list')) {
                        list.classList.toggle('open');
                        const toggle = this.querySelector('.toggle-icon');
                        if (toggle) {
                            toggle.textContent = list.classList.contains('open') ? '▼' : '▶';
                            toggle.classList.toggle('open', list.classList.contains('open'));
                        }
                    }
                    const wasActive = this.classList.contains('active');
                    el.typeFilters.querySelectorAll('.category-item').forEach(function(el2) { el2.classList.remove('active'); });
                    if (wasActive) {
                        delete AxiomMedia.currentFilters.category_type;
                        delete AxiomMedia.currentFilters.category_subtype;
                        delete AxiomMedia.currentFilters.category_sub_subtype;
                    } else {
                        this.classList.add('active');
                        AxiomMedia.currentFilters.category_type = this.dataset.value;
                        delete AxiomMedia.currentFilters.category_subtype;
                        delete AxiomMedia.currentFilters.category_sub_subtype;
                    }
                    AxiomMedia.broadcastFilters();
                });
            });

            el.typeFilters.querySelectorAll('.subtype-parent').forEach(function(parent) {
                parent.addEventListener('click', function(e) {
                    if (e.target.classList.contains('toggle-icon-sub')) return;
                    e.stopPropagation();
                    const list = this.nextElementSibling;
                    if (list && list.classList.contains('sub-subtype-list')) {
                        list.classList.toggle('open');
                        const toggle = this.querySelector('.toggle-icon-sub');
                        if (toggle) {
                            toggle.textContent = list.classList.contains('open') ? '▼' : '▶';
                            toggle.classList.toggle('open', list.classList.contains('open'));
                        }
                    }
                    const wasActive = this.classList.contains('active');
                    el.typeFilters.querySelectorAll('.subtype-parent, .sub-subtype-item').forEach(function(el2) { el2.classList.remove('active'); });
                    if (wasActive) {
                        delete AxiomMedia.currentFilters.category_subtype;
                    } else {
                        this.classList.add('active');
                        AxiomMedia.currentFilters.category_subtype = this.dataset.value;
                        delete AxiomMedia.currentFilters.category_sub_subtype;
                    }
                    AxiomMedia.broadcastFilters();
                });
            });

            el.typeFilters.querySelectorAll('.sub-subtype-item').forEach(function(item) {
                item.addEventListener('click', function(e) {
                    e.stopPropagation();
                    const wasActive = this.classList.contains('active');
                    el.typeFilters.querySelectorAll('.sub-subtype-item').forEach(function(el2) { el2.classList.remove('active'); });
                    if (wasActive) delete AxiomMedia.currentFilters.category_sub_subtype;
                    else {
                        this.classList.add('active');
                        AxiomMedia.currentFilters.category_sub_subtype = this.dataset.value;
                    }
                    AxiomMedia.broadcastFilters();
                });
            });
        } else {
            el.typeFilters.innerHTML = '<div style="color:rgba(255,255,255,0.3);font-size:12px;padding:8px;">No types</div>';
        }
    }

    if (el.actorFilters) {
        if (data.actors && data.actors.length > 0) {
            el.actorFilters.innerHTML = data.actors.map(actor =>
                `<div class="blur-effect-high rain-drop-effect category-item ${AxiomMedia.currentFilters.actor === actor ? 'active' : ''}" data-type="actor" data-value="${actor}">
                    ${ICONS.user} ${actor}
                    <span class="badge">${data.actor_counts?.[actor] || 0}</span>
                </div>`
            ).join('');
        } else {
            el.actorFilters.innerHTML = `<div style="color:rgba(255,255,255,0.3);font-size:12px;padding:8px;">No actors</div>`;
        }
    }

    if (el.tagFilters) {
        if (data.tags && data.tags.length > 0) {
            el.tagFilters.innerHTML = data.tags.map(tag =>
                `<span class="tag-item ${AxiomMedia.currentFilters.tag === tag ? 'active' : ''}" data-type="tag" data-value="${tag}">#${tag}</span>`
            ).join('');
        } else {
            el.tagFilters.innerHTML = `<div style="color:rgba(255,255,255,0.3);font-size:12px;padding:8px;">No tags</div>`;
        }
    }

    // ⭐ Event Listeners برای filter-item های معمولی
    document.querySelectorAll('.category-item:not(.type-parent):not(.subtype-parent):not(.sub-subtype-item)').forEach(item => {
        item.addEventListener('click', function() {
            const type = this.dataset.type;
            const value = this.dataset.value;
            if (!type || !value) return;
            this.classList.toggle('active');
            if (['subcategory', 'actor', 'channel'].includes(type)) {
                document.querySelectorAll(`[data-type="${type}"]`).forEach(el2 => {
                    if (el2 !== this) el2.classList.remove('active');
                });
            }
            if (this.classList.contains('active')) AxiomMedia.currentFilters[type] = value;
            else delete AxiomMedia.currentFilters[type];
            AxiomMedia.broadcastFilters();
        });
    });


    // ⭐ Region Flags
    if (el.regionFilters) {
        const regionCounts = data.region_counts || {};
        const currentRegion = AxiomMedia.currentFilters.region;

        el.regionFilters.querySelectorAll('.region-flag').forEach(flag => {
            const region = flag.dataset.region;
            const count = regionCounts[region] || 0;
            const badge = flag.querySelector('.region-badge');
            if (badge) badge.textContent = count;

            if (currentRegion === region) {
                flag.classList.add('active');
            } else {
                flag.classList.remove('active');
            }

            if (count === 0) {
                flag.classList.add('empty');
            } else {
                flag.classList.remove('empty');
            }
        });

        // یه بار event listener بذار
        if (!el.regionFilters.dataset.bound) {
            el.regionFilters.dataset.bound = '1';
            el.regionFilters.querySelectorAll('.region-flag').forEach(flag => {
                flag.addEventListener('click', function() {
                    const region = this.dataset.region;
                    const wasActive = this.classList.contains('active');

                    el.regionFilters.querySelectorAll('.region-flag').forEach(f => f.classList.remove('active'));

                    if (wasActive) {
                        delete AxiomMedia.currentFilters.region;
                    } else {
                        this.classList.add('active');
                        AxiomMedia.currentFilters.region = region;
                    }

                    AxiomMedia.broadcastFilters();
                });
            });
        }
    }
}

// ⭐ به Core وصل کن
AxiomMedia.onUpdateFilters = updateFilters;
AxiomMedia.onUpdateStars = loadStarsPanel;

// ============================================================
// ===== Stars Panel =====
// ============================================================
function initStarsPanel() {
    if (el.starsPanelClose) {
        el.starsPanelClose.addEventListener('click', () => {
            if (el.starsPanel) el.starsPanel.classList.remove('open');
            const message = { type: 'axiom:starsStateChanged', open: false, ts: Date.now() };
            if (window.parent !== window) window.parent.postMessage(message, '*');
            if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
            try { localStorage.setItem('axiom:starsStateChanged', JSON.stringify(message)); } catch (e) {}
        });
    }
}

AxiomMedia.onToggleStars = function(open) {
    if (!el.starsPanel) return;
    if (open === undefined) {
        el.starsPanel.classList.toggle('open');
    } else if (open) {
        el.starsPanel.classList.add('open');
    } else {
        el.starsPanel.classList.remove('open');
    }
};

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
            if (AxiomMedia.currentFilters.star === star) delete AxiomMedia.currentFilters.star;
            else { AxiomMedia.currentFilters.star = star; this.classList.add('active'); }
            AxiomMedia.broadcastFilters();
        });
    });
}

// ============================================================
// ===== Age Slider =====
// ============================================================
function initAgeSlider() {
    if (!el.ageSlider || !el.ageSliderValue) return;
    el.ageSlider.value = 0;
    el.ageSliderValue.textContent = 'Off';
    el.ageSlider.addEventListener('input', function() {
        const index = parseInt(this.value) || 0;
        const selected = AxiomMedia.AGE_GROUPS[index] || AxiomMedia.AGE_GROUPS[0];
        el.ageSliderValue.textContent = selected.label;
        if (selected.value) AxiomMedia.currentFilters.age_group = selected.value;
        else delete AxiomMedia.currentFilters.age_group;
        AxiomMedia.broadcastFilters();
    });
}

// ============================================================
// ===== Clear Filters =====
// ============================================================
function initClearFilters() {
    if (!el.clearFilters) return;
    el.clearFilters.addEventListener('click', function() {
        AxiomMedia.currentFilters = { region: 'usa' };

        document.querySelectorAll('.category-item, .tag-item, .star-profile-item').forEach(el2 => el2.classList.remove('active'));
        document.querySelectorAll('.subtype-list, .sub-subtype-list').forEach(el2 => el2.classList.remove('open'));
        document.querySelectorAll('.toggle-icon, .toggle-icon-sub').forEach(el2 => {
            el2.textContent = '▶';
            el2.classList.remove('open');
        });

        if (el.ageSlider) el.ageSlider.value = 0;
        if (el.ageSliderValue) el.ageSliderValue.textContent = 'Off';

        if (el.regionFilters) {
            el.regionFilters.querySelectorAll('.region-flag').forEach(f => f.classList.remove('active'));
            const usaFlag = el.regionFilters.querySelector('.region-flag[data-region="usa"]');
            if (usaFlag) usaFlag.classList.add('active');
        }

        AxiomMedia.broadcastFilters();
    });
}

// ============================================================
// ===== Media Type Switcher =====
// ============================================================
function initMediaTypeSwitcher() {
    const switcher = document.querySelector('.media-type-switcher');
    if (!switcher) return;

    switcher.setAttribute('data-active', AxiomMedia.currentMediaType);

    switcher.querySelectorAll('.media-type-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const newType = this.dataset.mediaType;
            if (newType === AxiomMedia.currentMediaType) return;

            const message = {
                type: 'axiom:changeMediaType',
                mediaType: newType,
                ts: Date.now()
            };

            // ⭐ ارسال به main
            if (window.parent !== window) window.parent.postMessage(message, '*');
            if (AxiomMedia.axiomChannel) AxiomMedia.axiomChannel.postMessage(message);
            try { localStorage.setItem('axiom:changeMediaType', JSON.stringify(message)); } catch (e) {}

            // ⭐ آپدیت state سایدبار
            AxiomMedia.currentMediaType = newType;
            AxiomMedia.currentFilters = { region: 'usa' };

            // ⭐ آپدیت UI
            switcher.setAttribute('data-active', newType);
            switcher.querySelectorAll('.media-type-btn').forEach(b => {
                b.classList.toggle('active', b.dataset.mediaType === newType);
            });

            updateSidebarHeader(newType);
            updateChannelsVisibility(newType);
            updateRegionVisibility(newType);

            // ⭐ ریست Age Slider
            if (el.ageSlider) el.ageSlider.value = 0;
            if (el.ageSliderValue) el.ageSliderValue.textContent = 'Off';

            // ⭐ لود فیلترهای جدید
            loadInitialData();
        });
    });
}

function updateSidebarHeader(mediaType) {
    const header = document.querySelector('.sidebar-header h2');
    if (!header) return;
    const iconSvg = mediaType === 'videos'
        ? '<svg class="header-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/></svg>'
        : '<svg class="header-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>';
    header.innerHTML = iconSvg + ' ' + mediaType.charAt(0).toUpperCase() + mediaType.slice(1);
}

function updateChannelsVisibility(mediaType) {
    const channelsSection = document.getElementById('channelFilters')?.closest('.filter-section');
    if (channelsSection) {
        channelsSection.style.display = mediaType === 'videos' ? '' : 'none';
    }
}

function updateRegionVisibility(mediaType) {
    const regionSection = document.getElementById('regionFilters')?.closest('.filter-section');
    if (regionSection) {
        regionSection.style.display = mediaType === 'videos' ? '' : 'none';
    }
}

// ============================================================
// ===== Load on Startup =====
// ============================================================
async function loadInitialData() {
    try {
        const endpoint = AxiomMedia.currentMediaType === 'videos'
            ? '/api/videos/filters'
            : '/api/pictures/filters';
        const response = await fetch(endpoint);
        const data = await response.json();
        updateFilters(data);
        if (data.stars) loadStarsPanel(data.stars, data.star_counts);
    } catch (error) {
        console.error('❌ Sidebar error:', error);
    }
}

function init() {
    initStarsPanel();
    initAgeSlider();
    initClearFilters();
    initMediaTypeSwitcher();   // ⭐ Switcher
    loadInitialData();

    // ⭐ اگر در حالت pictures هستیم، Channels و Region رو مخفی کن
    if (AxiomMedia.currentMediaType === 'pictures') {
        updateChannelsVisibility('pictures');
        updateRegionVisibility('pictures');
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}

console.log('✅ Axiom Sidebar loaded');

} // end isSidebarFrame