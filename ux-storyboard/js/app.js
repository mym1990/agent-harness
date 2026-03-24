// ===== State =====
const STORAGE_KEY = 'ux-storyboard-data';

let state = {
  sections: []
};

// ===== Persistence =====
function save() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
}

function load() {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (raw) {
    try { state = JSON.parse(raw); } catch (e) { /* ignore corrupt data */ }
  }
  if (!state.sections || !state.sections.length) {
    state.sections = [
      { id: uid(), name: 'Inspiration', cards: [] },
      { id: uid(), name: 'User Flows', cards: [] },
      { id: uid(), name: 'Wireframes', cards: [] }
    ];
    save();
  }
}

// ===== Utility =====
function uid() {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

// ===== DOM References =====
const board = document.getElementById('board');
const addSectionBtn = document.getElementById('add-section-btn');
const exportBtn = document.getElementById('export-btn');
const importBtn = document.getElementById('import-btn');
const importFile = document.getElementById('import-file');

// Card modal
const cardModal = document.getElementById('card-modal');
const modalTitle = document.getElementById('modal-title');
const cardTitleInput = document.getElementById('card-title-input');
const cardNoteInput = document.getElementById('card-note-input');
const cardLinkInput = document.getElementById('card-link-input');
const cardTagsInput = document.getElementById('card-tags-input');
const cardImageInput = document.getElementById('card-image-input');
const imageUploadArea = document.getElementById('image-upload-area');
const imagePreview = document.getElementById('image-preview');
const previewImg = document.getElementById('preview-img');
const removeImageBtn = document.getElementById('remove-image-btn');
const cardSaveBtn = document.getElementById('card-save-btn');

// Section modal
const sectionModal = document.getElementById('section-modal');
const sectionNameInput = document.getElementById('section-name-input');
const sectionSaveBtn = document.getElementById('section-save-btn');

// ===== Modal State =====
let currentEditCard = null; // { sectionId, cardId } or null for new
let currentSectionId = null;
let pendingImageData = null;

// ===== Render =====
function render() {
  board.innerHTML = '';
  state.sections.forEach(section => {
    board.appendChild(renderSection(section));
  });
}

function renderSection(section) {
  const el = document.createElement('div');
  el.className = 'section';
  el.dataset.sectionId = section.id;

  el.innerHTML = `
    <div class="section-header">
      <h2 contenteditable="false">${escapeHtml(section.name)}</h2>
      <div class="section-actions">
        <button class="btn btn-ghost btn-small add-card-btn" title="Add card">+ Card</button>
        <button class="btn btn-ghost btn-small rename-section-btn" title="Rename">Rename</button>
        <button class="btn btn-ghost btn-small move-section-up-btn" title="Move up">&uarr;</button>
        <button class="btn btn-ghost btn-small move-section-down-btn" title="Move down">&darr;</button>
        <button class="btn btn-ghost btn-small delete-section-btn" title="Delete section">&times;</button>
      </div>
    </div>
    <div class="section-cards" data-section-id="${section.id}">
      ${section.cards.length === 0
        ? '<div class="section-empty">Drag cards here or click "+ Card" to add</div>'
        : section.cards.map(card => renderCardHtml(card)).join('')}
    </div>
  `;

  // Section events
  const h2 = el.querySelector('h2');

  el.querySelector('.add-card-btn').onclick = () => openCardModal(section.id);
  el.querySelector('.rename-section-btn').onclick = () => {
    h2.contentEditable = 'true';
    h2.focus();
    selectAll(h2);
  };

  h2.addEventListener('blur', () => {
    h2.contentEditable = 'false';
    const newName = h2.textContent.trim();
    if (newName) {
      section.name = newName;
      save();
    } else {
      h2.textContent = section.name;
    }
  });

  h2.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); h2.blur(); }
  });

  el.querySelector('.move-section-up-btn').onclick = () => moveSection(section.id, -1);
  el.querySelector('.move-section-down-btn').onclick = () => moveSection(section.id, 1);
  el.querySelector('.delete-section-btn').onclick = () => {
    if (confirm(`Delete section "${section.name}" and all its cards?`)) {
      state.sections = state.sections.filter(s => s.id !== section.id);
      save();
      render();
    }
  };

  // Card events within section
  el.querySelectorAll('.card').forEach(cardEl => {
    const cardId = cardEl.dataset.cardId;

    cardEl.querySelector('.card-edit-btn').onclick = (e) => {
      e.stopPropagation();
      openCardModal(section.id, cardId);
    };

    cardEl.querySelector('.card-delete-btn').onclick = (e) => {
      e.stopPropagation();
      section.cards = section.cards.filter(c => c.id !== cardId);
      save();
      render();
    };

    // Drag start
    cardEl.addEventListener('dragstart', (e) => {
      cardEl.classList.add('dragging');
      e.dataTransfer.setData('text/plain', JSON.stringify({ sectionId: section.id, cardId }));
      e.dataTransfer.effectAllowed = 'move';
    });

    cardEl.addEventListener('dragend', () => {
      cardEl.classList.remove('dragging');
    });
  });

  // Drop zone
  const cardsContainer = el.querySelector('.section-cards');
  cardsContainer.addEventListener('dragover', (e) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    cardsContainer.classList.add('drag-over');
  });

  cardsContainer.addEventListener('dragleave', () => {
    cardsContainer.classList.remove('drag-over');
  });

  cardsContainer.addEventListener('drop', (e) => {
    e.preventDefault();
    cardsContainer.classList.remove('drag-over');
    try {
      const data = JSON.parse(e.dataTransfer.getData('text/plain'));
      moveCard(data.sectionId, data.cardId, section.id);
    } catch (err) { /* ignore bad drops */ }
  });

  return el;
}

function renderCardHtml(card) {
  const imageHtml = card.image
    ? `<img class="card-image" src="${escapeHtml(card.image)}" alt="">`
    : '';

  const linkHtml = card.link
    ? `<a class="card-link" href="${escapeHtml(card.link)}" target="_blank" rel="noopener">${escapeHtml(truncate(card.link, 40))}</a>`
    : '';

  const tagsHtml = (card.tags || [])
    .map(t => `<span class="tag">${escapeHtml(t)}</span>`)
    .join('');

  return `
    <div class="card" draggable="true" data-card-id="${card.id}">
      <div class="card-actions">
        <button class="card-action-btn card-edit-btn" title="Edit">&#9998;</button>
        <button class="card-action-btn card-delete-btn" title="Delete">&times;</button>
      </div>
      ${imageHtml}
      <div class="card-body">
        <div class="card-title">${escapeHtml(card.title)}</div>
        ${card.note ? `<div class="card-note">${escapeHtml(card.note)}</div>` : ''}
        ${linkHtml}
        ${tagsHtml ? `<div class="card-tags">${tagsHtml}</div>` : ''}
      </div>
    </div>
  `;
}

function truncate(str, len) {
  return str.length > len ? str.slice(0, len) + '...' : str;
}

function selectAll(el) {
  const range = document.createRange();
  range.selectNodeContents(el);
  const sel = window.getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
}

// ===== Section Operations =====
function moveSection(sectionId, direction) {
  const idx = state.sections.findIndex(s => s.id === sectionId);
  const newIdx = idx + direction;
  if (newIdx < 0 || newIdx >= state.sections.length) return;
  [state.sections[idx], state.sections[newIdx]] = [state.sections[newIdx], state.sections[idx]];
  save();
  render();
}

// ===== Card Operations =====
function moveCard(fromSectionId, cardId, toSectionId) {
  const fromSection = state.sections.find(s => s.id === fromSectionId);
  const toSection = state.sections.find(s => s.id === toSectionId);
  if (!fromSection || !toSection) return;

  const cardIdx = fromSection.cards.findIndex(c => c.id === cardId);
  if (cardIdx === -1) return;

  const [card] = fromSection.cards.splice(cardIdx, 1);
  toSection.cards.push(card);
  save();
  render();
}

// ===== Card Modal =====
function openCardModal(sectionId, cardId) {
  currentSectionId = sectionId;
  pendingImageData = null;

  if (cardId) {
    const section = state.sections.find(s => s.id === sectionId);
    const card = section.cards.find(c => c.id === cardId);
    currentEditCard = { sectionId, cardId };
    modalTitle.textContent = 'Edit Card';
    cardTitleInput.value = card.title || '';
    cardNoteInput.value = card.note || '';
    cardLinkInput.value = card.link || '';
    cardTagsInput.value = (card.tags || []).join(', ');
    if (card.image) {
      pendingImageData = card.image;
      previewImg.src = card.image;
      imagePreview.classList.remove('hidden');
      imageUploadArea.classList.add('hidden');
    } else {
      imagePreview.classList.add('hidden');
      imageUploadArea.classList.remove('hidden');
    }
  } else {
    currentEditCard = null;
    modalTitle.textContent = 'Add Card';
    cardTitleInput.value = '';
    cardNoteInput.value = '';
    cardLinkInput.value = '';
    cardTagsInput.value = '';
    imagePreview.classList.add('hidden');
    imageUploadArea.classList.remove('hidden');
  }

  cardModal.classList.remove('hidden');
  cardTitleInput.focus();
}

function closeCardModal() {
  cardModal.classList.add('hidden');
  cardImageInput.value = '';
  pendingImageData = null;
}

function saveCard() {
  const title = cardTitleInput.value.trim();
  if (!title) { cardTitleInput.focus(); return; }

  const cardData = {
    title,
    note: cardNoteInput.value.trim(),
    link: cardLinkInput.value.trim(),
    tags: cardTagsInput.value.split(',').map(t => t.trim()).filter(Boolean),
    image: pendingImageData || null
  };

  if (currentEditCard) {
    const section = state.sections.find(s => s.id === currentEditCard.sectionId);
    const card = section.cards.find(c => c.id === currentEditCard.cardId);
    Object.assign(card, cardData);
  } else {
    const section = state.sections.find(s => s.id === currentSectionId);
    section.cards.push({ id: uid(), ...cardData });
  }

  save();
  render();
  closeCardModal();
}

// ===== Image Handling =====
function handleImageFile(file) {
  if (!file || !file.type.startsWith('image/')) return;
  const reader = new FileReader();
  reader.onload = (e) => {
    pendingImageData = e.target.result;
    previewImg.src = pendingImageData;
    imagePreview.classList.remove('hidden');
    imageUploadArea.classList.add('hidden');
  };
  reader.readAsDataURL(file);
}

imageUploadArea.addEventListener('click', () => cardImageInput.click());

imageUploadArea.addEventListener('dragover', (e) => {
  e.preventDefault();
  e.stopPropagation();
  imageUploadArea.classList.add('drag-hover');
});

imageUploadArea.addEventListener('dragleave', () => {
  imageUploadArea.classList.remove('drag-hover');
});

imageUploadArea.addEventListener('drop', (e) => {
  e.preventDefault();
  e.stopPropagation();
  imageUploadArea.classList.remove('drag-hover');
  handleImageFile(e.dataTransfer.files[0]);
});

cardImageInput.addEventListener('change', (e) => {
  handleImageFile(e.target.files[0]);
});

removeImageBtn.addEventListener('click', () => {
  pendingImageData = null;
  previewImg.src = '';
  imagePreview.classList.add('hidden');
  imageUploadArea.classList.remove('hidden');
  cardImageInput.value = '';
});

// ===== Section Modal =====
addSectionBtn.addEventListener('click', () => {
  sectionNameInput.value = '';
  sectionModal.classList.remove('hidden');
  sectionNameInput.focus();
});

sectionSaveBtn.addEventListener('click', () => {
  const name = sectionNameInput.value.trim();
  if (!name) { sectionNameInput.focus(); return; }
  state.sections.push({ id: uid(), name, cards: [] });
  save();
  render();
  sectionModal.classList.add('hidden');
});

sectionNameInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') sectionSaveBtn.click();
});

// ===== Modal Close Handlers =====
document.querySelectorAll('.modal-close').forEach(btn => {
  btn.addEventListener('click', () => {
    cardModal.classList.add('hidden');
    sectionModal.classList.add('hidden');
  });
});

document.querySelectorAll('.modal-backdrop').forEach(el => {
  el.addEventListener('click', () => {
    cardModal.classList.add('hidden');
    sectionModal.classList.add('hidden');
  });
});

cardSaveBtn.addEventListener('click', saveCard);

cardTitleInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') saveCard();
});

// ===== Export / Import =====
exportBtn.addEventListener('click', () => {
  const blob = new Blob([JSON.stringify(state, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `ux-storyboard-${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(url);
});

importBtn.addEventListener('click', () => importFile.click());

importFile.addEventListener('change', (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = (ev) => {
    try {
      const imported = JSON.parse(ev.target.result);
      if (imported.sections && Array.isArray(imported.sections)) {
        state = imported;
        save();
        render();
      } else {
        alert('Invalid storyboard file.');
      }
    } catch (err) {
      alert('Could not read file.');
    }
  };
  reader.readAsText(file);
  importFile.value = '';
});

// ===== Keyboard Shortcuts =====
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    cardModal.classList.add('hidden');
    sectionModal.classList.add('hidden');
  }
});

// ===== Init =====
load();
render();
