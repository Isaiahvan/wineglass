"""Enhanced drag and drop grid using Streamlit components."""

import streamlit as st
import streamlit.components.v1 as components
from typing import List, Dict, Any, Optional, Callable
import json


def render_drag_drop_widget_grid(
    widgets: List[Dict[str, Any]], 
    layout_manager,
    on_reorder: Optional[Callable] = None
):
    """Render widgets in a drag-and-drop grid.
    
    Args:
        widgets: List of widget dictionaries
        layout_manager: LayoutManager instance
        on_reorder: Optional callback when widgets are reordered
    """
    widget_data = [
        {
            "id": w.get("widget_id"),
            "name": w.get("name", "Unnamed"),
            "width": w.get("width", 4),
            "row": w.get("position", {}).get("row", 0),
            "col": w.get("position", {}).get("col", 0),
        }
        for w in widgets
    ]
    
    widget_data_json = json.dumps(widget_data)
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <style>
            * {{
                box-sizing: border-box;
            }}
            .widget-grid {{
                display: grid;
                grid-template-columns: repeat(12, 1fr);
                gap: 1rem;
                padding: 1rem;
                width: 100%;
            }}
            .widget-card {{
                background: white;
                border: 2px solid #e0e0e0;
                border-radius: 0.5rem;
                padding: 1rem;
                cursor: move;
                transition: all 0.2s ease;
                position: relative;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }}
            .widget-card:hover {{
                border-color: #ff4b4b;
                box-shadow: 0 4px 8px rgba(0,0,0,0.15);
                transform: translateY(-2px);
            }}
            .widget-card.dragging {{
                opacity: 0.5;
                border-color: #ff4b4b;
            }}
            .widget-card.drag-over {{
                border-color: #ff4b4b;
                background: #fff5f5;
                border-style: dashed;
            }}
            .widget-header {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 0.5rem;
                padding-bottom: 0.5rem;
                border-bottom: 1px solid #e0e0e0;
            }}
            .widget-title {{
                font-weight: bold;
                font-size: 0.9em;
            }}
            .resize-handle {{
                position: absolute;
                right: 0;
                top: 0;
                width: 8px;
                height: 100%;
                cursor: ew-resize;
                background: transparent;
                opacity: 0;
                transition: opacity 0.2s;
            }}
            .widget-card:hover .resize-handle {{
                opacity: 1;
                background: linear-gradient(to right, transparent, rgba(255, 75, 75, 0.3));
            }}
            .resize-handle:hover {{
                background: linear-gradient(to right, transparent, rgba(255, 75, 75, 0.6)) !important;
            }}
        </style>
    </head>
    <body>
        <div class="widget-grid" id="widget-grid">
            {_generate_widget_cards_html(widget_data)}
        </div>
        <script>
            (function() {{
                const widgetData = {widget_data_json};
                let draggedElement = null;
                let draggedIndex = null;
                let isResizing = false;
                let resizeTarget = null;
                let startX = 0;
                let startWidth = 0;
                
                function initializeDragDrop() {{
                    const widgetCards = document.querySelectorAll('.widget-card');
                    
                    widgetCards.forEach((card, index) => {{
                        const widgetId = card.getAttribute('data-widget-id');
                        const width = parseInt(card.getAttribute('data-width'));
                        
                        card.setAttribute('draggable', 'true');
                        card.setAttribute('data-index', index);
                        
                        // Drag and drop handlers
                        card.addEventListener('dragstart', (e) => {{
                            draggedElement = card;
                            draggedIndex = index;
                            card.classList.add('dragging');
                            e.dataTransfer.effectAllowed = 'move';
                            e.dataTransfer.setData('text/html', card.innerHTML);
                        }});
                        
                        card.addEventListener('dragend', (e) => {{
                            card.classList.remove('dragging');
                            document.querySelectorAll('.widget-card').forEach(el => {{
                                el.classList.remove('drag-over');
                            }});
                        }});
                        
                        card.addEventListener('dragover', (e) => {{
                            e.preventDefault();
                            if (draggedElement !== card) {{
                                e.dataTransfer.dropEffect = 'move';
                                card.classList.add('drag-over');
                            }}
                        }});
                        
                        card.addEventListener('dragleave', (e) => {{
                            card.classList.remove('drag-over');
                        }});
                        
                        card.addEventListener('drop', (e) => {{
                            e.preventDefault();
                            card.classList.remove('drag-over');
                            
                            if (draggedElement && draggedElement !== card) {{
                                const dropIndex = parseInt(card.getAttribute('data-index'));
                                const reorderedIds = [];
                                
                                // Reorder widget data
                                const newOrder = [...widgetData];
                                const [movedItem] = newOrder.splice(draggedIndex, 1);
                                newOrder.splice(dropIndex, 0, movedItem);
                                
                                newOrder.forEach((w, idx) => {{
                                    reorderedIds.push({{
                                        widget_id: w.id,
                                        new_index: idx
                                    }});
                                }});
                                
                                // Send to Streamlit
                                window.parent.postMessage({{
                                    type: 'widget_reorder',
                                    widget_ids: reorderedIds
                                }}, '*');
                            }}
                        }});
                        
                        // Resize handle
                        const resizeHandle = card.querySelector('.resize-handle');
                        if (resizeHandle) {{
                            resizeHandle.addEventListener('mousedown', (e) => {{
                                e.preventDefault();
                                e.stopPropagation();
                                isResizing = true;
                                resizeTarget = card;
                                startX = e.clientX;
                                startWidth = width;
                                
                                document.addEventListener('mousemove', handleResize);
                                document.addEventListener('mouseup', stopResize);
                            }});
                        }}
                    }});
                }}
                
                function handleResize(e) {{
                    if (!isResizing || !resizeTarget) return;
                    
                    const deltaX = e.clientX - startX;
                    const gridColWidth = resizeTarget.parentElement.offsetWidth / 12;
                    const deltaCols = Math.round(deltaX / gridColWidth);
                    const newWidth = Math.max(1, Math.min(12, startWidth + deltaCols));
                    
                    if (newWidth !== startWidth) {{
                        resizeTarget.style.gridColumn = `span ${{newWidth}}`;
                        resizeTarget.setAttribute('data-width', newWidth);
                    }}
                }}
                
                function stopResize() {{
                    if (isResizing && resizeTarget) {{
                        const newWidth = parseInt(resizeTarget.getAttribute('data-width'));
                        const widgetId = resizeTarget.getAttribute('data-widget-id');
                        
                        window.parent.postMessage({{
                            type: 'widget_resize',
                            widget_id: widgetId,
                            new_width: newWidth
                        }}, '*');
                    }}
                    
                    isResizing = false;
                    resizeTarget = null;
                }}
                
                // Initialize when DOM is ready
                if (document.readyState === 'loading') {{
                    document.addEventListener('DOMContentLoaded', initializeDragDrop);
                }} else {{
                    initializeDragDrop();
                }}
            }})();
        </script>
    </body>
    </html>
    """
    
    return components.html(html, height=800)


def _generate_widget_cards_html(widget_data: List[Dict[str, Any]]) -> str:
    """Generate HTML for widget cards."""
    html_items = []
    for widget in widget_data:
        widget_id = widget.get("id", "")
        widget_name = widget.get("name", "Unnamed Widget")
        width = widget.get("width", 4)
        html_items.append(f"""
            <div class="widget-card" 
                 data-widget-id="{widget_id}" 
                 data-width="{width}"
                 style="grid-column: span {width};">
                <div class="widget-header">
                    <span class="widget-title">{widget_name}</span>
                </div>
                <div class="widget-content">
                    Widget content will be rendered here
                </div>
                <div class="resize-handle" title="Drag to resize"></div>
            </div>
        """)
    return "".join(html_items)
