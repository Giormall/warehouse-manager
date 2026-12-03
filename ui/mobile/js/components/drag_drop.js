// Warehouse Manager - Drag & Drop Manager
// Reorder lists with drag and drop

class DragDropManager {
    constructor() {
        this.draggedItem = null;
        this.placeholder = null;
    }

    // Enable drag & drop on a list
    enable(containerSelector, options = {}) {
        const container = document.querySelector(containerSelector);
        if (!container) return;

        this.container = container;
        this.options = {
            itemSelector: options.itemSelector || '[data-id]',
            handleSelector: options.handleSelector || '.drag-handle',
            onReorder: options.onReorder || (() => {}),
            ...options
        };

        // Add drag handles if not present
        container.querySelectorAll(this.options.itemSelector).forEach(item => {
            if (!item.querySelector('.drag-handle')) {
                const handle = document.createElement('div');
                handle.className = 'drag-handle';
                handle.innerHTML = '⋮⋮';
                item.insertBefore(handle, item.firstChild);
            }
            this.makeItemDraggable(item);
        });

        // Create placeholder
        this.placeholder = document.createElement('div');
        this.placeholder.className = 'drag-placeholder';

        this.addStyles();
    }

    // Make item draggable
    makeItemDraggable(item) {
        const handle = item.querySelector('.drag-handle');
        
        // Touch events
        handle.addEventListener('touchstart', (e) => this.onDragStart(e, item), { passive: false });
        document.addEventListener('touchmove', (e) => this.onDragMove(e), { passive: false });
        document.addEventListener('touchend', (e) => this.onDragEnd(e));

        // Mouse events
        handle.addEventListener('mousedown', (e) => this.onDragStart(e, item));
        document.addEventListener('mousemove', (e) => this.onDragMove(e));
        document.addEventListener('mouseup', (e) => this.onDragEnd(e));
    }

    // Drag start
    onDragStart(e, item) {
        e.preventDefault();
        
        this.draggedItem = item;
        this.startY = this.getY(e);
        this.itemHeight = item.offsetHeight;
        
        // Store original position
        this.originalIndex = Array.from(this.container.children).indexOf(item);
        
        // Style dragged item
        item.classList.add('dragging');
        
        // Insert placeholder
        item.parentNode.insertBefore(this.placeholder, item.nextSibling);
        this.placeholder.style.height = `${this.itemHeight}px`;
        
        // Vibration feedback
        if (navigator.vibrate) navigator.vibrate(50);
    }

    // Drag move
    onDragMove(e) {
        if (!this.draggedItem) return;
        e.preventDefault();

        const currentY = this.getY(e);
        const deltaY = currentY - this.startY;

        // Move dragged item visually
        this.draggedItem.style.transform = `translateY(${deltaY}px)`;

        // Find the element we're hovering over
        const items = Array.from(this.container.querySelectorAll(this.options.itemSelector + ':not(.dragging)'));
        
        for (const item of items) {
            const rect = item.getBoundingClientRect();
            const midY = rect.top + rect.height / 2;

            if (currentY < midY && item !== this.placeholder.previousElementSibling) {
                this.container.insertBefore(this.placeholder, item);
                break;
            } else if (currentY > midY && item === items[items.length - 1]) {
                this.container.appendChild(this.placeholder);
            }
        }
    }

    // Drag end
    onDragEnd(e) {
        if (!this.draggedItem) return;

        // Move item to placeholder position
        this.container.insertBefore(this.draggedItem, this.placeholder);
        
        // Clean up
        this.draggedItem.classList.remove('dragging');
        this.draggedItem.style.transform = '';
        this.placeholder.remove();

        // Get new order
        const newIndex = Array.from(this.container.children).indexOf(this.draggedItem);
        
        if (newIndex !== this.originalIndex) {
            // Get all IDs in new order
            const newOrder = Array.from(this.container.querySelectorAll(this.options.itemSelector))
                .map(item => parseInt(item.dataset.id));
            
            this.options.onReorder(newOrder, this.originalIndex, newIndex);
        }

        this.draggedItem = null;
    }

    // Get Y position from event
    getY(e) {
        return e.touches ? e.touches[0].clientY : e.clientY;
    }

    // Disable drag & drop
    disable() {
        if (this.container) {
            this.container.querySelectorAll('.drag-handle').forEach(h => h.remove());
        }
    }

    // Add styles
    addStyles() {
        if (document.getElementById('dragdrop-styles')) return;

        const style = document.createElement('style');
        style.id = 'dragdrop-styles';
        style.textContent = `
            .drag-handle {
                cursor: grab;
                padding: 10px 8px;
                color: #666;
                font-size: 16px;
                user-select: none;
                touch-action: none;
                flex-shrink: 0;
            }
            .drag-handle:active { cursor: grabbing; }
            
            .dragging {
                position: relative;
                z-index: 1000;
                opacity: 0.9;
                box-shadow: 0 10px 30px rgba(0,0,0,0.4);
                background: var(--card-bg, #1e3a5f) !important;
            }
            
            .drag-placeholder {
                background: rgba(255,215,0,0.1);
                border: 2px dashed #ffd700;
                border-radius: 8px;
                margin: 4px 0;
            }
            
            /* Make items flex to accommodate handle */
            [data-id] {
                display: flex;
                align-items: center;
            }
        `;
        document.head.appendChild(style);
    }
}

// Sortable list helper
class SortableList {
    constructor(api, entityType, containerSelector) {
        this.api = api;
        this.entityType = entityType;
        this.dragDrop = new DragDropManager();
        
        this.dragDrop.enable(containerSelector, {
            onReorder: (newOrder, from, to) => this.saveOrder(newOrder, from, to)
        });
    }

    async saveOrder(newOrder, from, to) {
        try {
            // Save new order to server
            await this.api.post(`/api/${this.entityType}/reorder`, { order: newOrder });
            showToast('Η σειρά αποθηκεύτηκε', 'success');
        } catch (error) {
            showToast('Σφάλμα αποθήκευσης σειράς', 'error');
            console.error('Reorder error:', error);
        }
    }

    disable() {
        this.dragDrop.disable();
    }
}

window.DragDropManager = DragDropManager;
window.SortableList = SortableList;
