"""Layout manager for dashboard widgets."""

import streamlit as st
from typing import List, Dict, Any, Optional
from .widget_registry import WidgetConfig


class LayoutManager:
    """Manages widget layout and positioning."""
    
    def __init__(self):
        # Only initialize if not already set - don't overwrite existing empty layout
        # Wrap in try/except to handle SessionInfo initialization issues during rerun
        try:
            if "dashboard_layout" not in st.session_state:
                st.session_state.dashboard_layout = []
            if "widget_positions" not in st.session_state:
                st.session_state.widget_positions = {}
            
            # Ensure it's actually a list, not None or something else
            if not isinstance(st.session_state.dashboard_layout, list):
                st.session_state.dashboard_layout = []
            if not isinstance(st.session_state.widget_positions, dict):
                st.session_state.widget_positions = {}
        except Exception:
            # Session state not ready yet (e.g., during rerun), will be initialized on first access
            pass
    
    def add_widget(self, widget: WidgetConfig, row: int, col: int):
        """Add a widget to the layout."""
        try:
            widget.position = {"row": row, "col": col}
            
            # Save widget to database for persistent storage
            try:
                from .widget_storage import get_widget_storage
                widget_storage = get_widget_storage()
                widget_storage.save_widget(widget)
            except Exception:
                pass  # Database save is optional, continue with session state
            
            # Ensure session state is initialized
            if "dashboard_layout" not in st.session_state:
                st.session_state.dashboard_layout = []
            if "widget_positions" not in st.session_state:
                st.session_state.widget_positions = {}
            
            # Check if widget already exists in layout
            existing_idx = None
            for idx, w in enumerate(st.session_state.dashboard_layout):
                if w.get("widget_id") == widget.widget_id:
                    existing_idx = idx
                    break
            
            widget_dict = widget.to_dict()
            
            if existing_idx is not None:
                st.session_state.dashboard_layout[existing_idx] = widget_dict
            else:
                st.session_state.dashboard_layout.append(widget_dict)
            
            st.session_state.widget_positions[widget.widget_id] = {"row": row, "col": col}
        except Exception:
            # Session state not ready, will be handled on next access
            pass
    
    def remove_widget(self, widget_id: str):
        """Remove a widget from the layout."""
        try:
            if "dashboard_layout" in st.session_state:
                st.session_state.dashboard_layout = [
                    w for w in st.session_state.dashboard_layout
                    if w.get("widget_id") != widget_id
                ]
            if "widget_positions" in st.session_state and widget_id in st.session_state.widget_positions:
                del st.session_state.widget_positions[widget_id]
        except Exception:
            # Session state not ready, will be handled on next access
            pass
    
    def update_widget_width(self, widget_id: str, width: int):
        """Update widget width."""
        try:
            if "dashboard_layout" not in st.session_state:
                return
            for widget in st.session_state.dashboard_layout:
                if widget.get("widget_id") == widget_id:
                    widget["width"] = width
                    # In flexbox mode, update flex_grow to match the desired width proportion
                    layout_mode = st.session_state.get("layout_mode", "flexbox")
                    if layout_mode == "flexbox":
                        # Calculate flex_grow based on desired width (as a proportion of 12)
                        # This allows the widget to maintain its desired size relative to others
                        if width <= 2:
                            widget["flex_grow"] = 1  # Small widget
                        elif width <= 4:
                            widget["flex_grow"] = 1  # Small-medium
                        elif width <= 6:
                            widget["flex_grow"] = 2  # Medium
                        elif width <= 8:
                            widget["flex_grow"] = 3  # Large-medium
                        else:
                            widget["flex_grow"] = 4  # Large
                    break
        except Exception:
            # Session state not ready, will be handled on next access
            pass
    
    def update_widget_position(self, widget_id: str, row: int, col: int):
        """Update widget position."""
        try:
            if "dashboard_layout" not in st.session_state:
                return
            for widget in st.session_state.dashboard_layout:
                if widget.get("widget_id") == widget_id:
                    widget["position"] = {"row": row, "col": col}
                    widget["visible"] = True
                    break
            
            if "widget_positions" not in st.session_state:
                st.session_state.widget_positions = {}
            st.session_state.widget_positions[widget_id] = {"row": row, "col": col}
        except Exception:
            # Session state not ready, will be handled on next access
            pass
    
    def toggle_widget_visibility(self, widget_id: str):
        """Toggle widget visibility."""
        try:
            if "dashboard_layout" not in st.session_state:
                return
            for widget in st.session_state.dashboard_layout:
                if widget.get("widget_id") == widget_id:
                    widget["visible"] = not widget.get("visible", True)
                    break
        except Exception:
            # Session state not ready, will be handled on next access
            pass
    
    def get_layout(self) -> List[Dict[str, Any]]:
        """Get current layout."""
        try:
            # Ensure layout exists and is a list
            if "dashboard_layout" not in st.session_state:
                st.session_state.dashboard_layout = []
            if not isinstance(st.session_state.dashboard_layout, list):
                st.session_state.dashboard_layout = []
            return st.session_state.dashboard_layout.copy()
        except Exception:
            # If session state isn't initialized, return empty list
            return []
    
    def set_layout(self, layout: List[Dict[str, Any]]):
        """Set layout from saved configuration."""
        try:
            # Ensure session state is initialized
            if "dashboard_layout" not in st.session_state:
                st.session_state.dashboard_layout = []
            if "widget_positions" not in st.session_state:
                st.session_state.widget_positions = {}
            
            # Set the layout
            st.session_state.dashboard_layout = layout.copy() if layout else []
            # Rebuild positions
            st.session_state.widget_positions = {
                w["widget_id"]: w.get("position", {"row": 0, "col": 0})
                for w in layout
            }
        except Exception:
            # Session state not ready, will be initialized on next access
            pass
    
    def _calculate_flexbox_widths(self, widgets: List[Dict[str, Any]], use_flexbox: bool = True) -> List[int]:
        """Calculate widget widths using flexbox logic.
        
        Args:
            widgets: List of widget dictionaries
            use_flexbox: If True, use flexbox sizing; otherwise use fixed widths
            
        Returns:
            List of widths (1-12 scale) for each widget
        """
        if not widgets:
            return []
        
        if not use_flexbox:
            # Use fixed widths from widget config
            return [w.get("width", 1) for w in widgets]
        
        # Convert widgets to WidgetConfig objects
        widget_configs = [WidgetConfig.from_dict(w) for w in widgets]
        
        # Get flex properties
        flex_grows = [w.flex_grow for w in widget_configs]
        min_widths = [w.min_width for w in widget_configs]
        
        # Calculate total flex grow
        total_flex_grow = sum(flex_grows)
        
        if total_flex_grow == 0:
            # Fallback to fixed widths if no flex grow
            return [w.get("width", 1) for w in widgets]
        
        # Calculate base widths proportional to flex_grow
        available_width = 12
        widths = []
        
        for i, widget in enumerate(widget_configs):
            # In flexbox mode, calculate proportional width based on flex_grow
            # Ignore manual width setting - let flexbox distribute space
            if total_flex_grow > 0:
                proportional_width = (flex_grows[i] / total_flex_grow) * available_width
            else:
                # Fallback: use widget's width or default to 3
                proportional_width = widget.width if widget.width > 0 else 3
            
            # Start with proportional width, but ensure minimum width constraint
            width = max(int(round(proportional_width)), min_widths[i])
            
            # Cap at 12 columns
            width = min(width, 12)
            
            widths.append(width)
        
        # Normalize widths to sum to exactly 12
        total_width = sum(widths)
        if total_width != 12:
            if total_width > 12:
                # Scale down proportionally while respecting min_widths
                # First, try to scale down proportionally
                scale_factor = 12 / total_width
                widths = [max(min_widths[i], int(round(w * scale_factor))) for i, w in enumerate(widths)]
                
                # Recalculate and distribute remainder
                total_width = sum(widths)
                if total_width < 12:
                    diff = 12 - total_width
                    # Add to widgets that can grow (not at max)
                    for _ in range(diff):
                        # Find widget with smallest width-to-flex ratio that isn't at max
                        best_idx = None
                        best_ratio = float('inf')
                        for idx in range(len(widths)):
                            if widths[idx] < 12:  # Not at max
                                ratio = widths[idx] / flex_grows[idx] if flex_grows[idx] > 0 else float('inf')
                                if ratio < best_ratio:
                                    best_ratio = ratio
                                    best_idx = idx
                        if best_idx is not None:
                            widths[best_idx] += 1
                elif total_width > 12:
                    # Still too wide, scale down more aggressively
                    diff = total_width - 12
                    for _ in range(diff):
                        # Find widget with largest width that can shrink
                        best_idx = None
                        best_width = -1
                        for idx in range(len(widths)):
                            if widths[idx] > min_widths[idx] and widths[idx] > best_width:
                                best_width = widths[idx]
                                best_idx = idx
                        if best_idx is not None:
                            widths[best_idx] -= 1
            else:
                # Add remainder to widgets proportionally
                diff = 12 - total_width
                # Distribute based on flex_grow
                for _ in range(diff):
                    # Find widget with best flex_grow ratio that isn't at max
                    best_idx = None
                    best_score = -1
                    for idx in range(len(widths)):
                        if widths[idx] < 12:  # Not at max
                            score = flex_grows[idx] / (widths[idx] + 1) if widths[idx] > 0 else flex_grows[idx]
                            if score > best_score:
                                best_score = score
                                best_idx = idx
                    if best_idx is not None:
                        widths[best_idx] += 1
        
        return widths
    
    def render_layout(self, renderer: callable, global_filters: Dict[str, Any] = None, data_fetcher: callable = None):
        """Render the current layout with flexbox support.
        
        Args:
            renderer: Function to render individual widgets
            global_filters: Deprecated - kept for backward compatibility
            data_fetcher: Function to fetch data for widgets
        """
        try:
            # Ensure session state is initialized
            if "dashboard_layout" not in st.session_state:
                st.session_state.dashboard_layout = []
        except Exception:
            # Session state not ready, skip rendering
            return
        
        # Get layout mode from session state (default to flexbox)
        layout_mode = st.session_state.get("layout_mode", "flexbox")
        use_flexbox = layout_mode == "flexbox"
        
        # Get all visible widgets
        visible_widgets = []
        try:
            for widget_dict in st.session_state.dashboard_layout:
                if widget_dict.get("visible", True):
                    visible_widgets.append(widget_dict)
        except Exception:
            return
        
        if not visible_widgets:
            return
        
        try:
            if use_flexbox:
                # Flexbox mode: ignore row grouping, tile widgets optimally
                self._render_flexbox_layout(visible_widgets, renderer, global_filters, data_fetcher)
            else:
                # Grid mode: use row-based grouping
                widgets_by_row: Dict[int, List[Dict[str, Any]]] = {}
                for widget_dict in visible_widgets:
                    widget = WidgetConfig.from_dict(widget_dict)
                    row = widget.position.get("row", 0)
                    if row not in widgets_by_row:
                        widgets_by_row[row] = []
                    widgets_by_row[row].append(widget_dict)
                
                # Render each row
                for row_num in sorted(widgets_by_row.keys()):
                    row_widgets = widgets_by_row[row_num]
                    self._render_grid_row(row_widgets, renderer, global_filters, data_fetcher)
        except Exception as e:
            # Session state not ready during rendering, skip
            st.error(f"Layout rendering error: {str(e)}")
            pass
    
    def _render_flexbox_layout(self, all_widgets: List[Dict[str, Any]], renderer: callable,
                              global_filters: Dict[str, Any], data_fetcher: callable):
        """Render all widgets using flexbox tiling logic - widgets tile side by side."""
        if not all_widgets:
            return
        
        # Organize widgets into rows that fit optimally
        current_row_widgets = []
        
        for widget_dict in all_widgets:
            widget = WidgetConfig.from_dict(widget_dict)
            
            # Try adding this widget to the current row
            test_row = current_row_widgets + [widget_dict]
            test_widths = self._calculate_flexbox_widths(test_row, use_flexbox=True)
            test_total_width = sum(test_widths)
            
            # Check if this widget fits in the current row
            # Allow some flexibility - if we're close to 12, it's okay
            if test_total_width <= 12:
                # Fits! Add to current row
                current_row_widgets.append(widget_dict)
            else:
                # Doesn't fit - render current row (if any) and start new one
                if current_row_widgets:
                    self._render_widget_batch(current_row_widgets, renderer, global_filters, data_fetcher, use_flexbox=True)
                # Start new row with this widget
                current_row_widgets = [widget_dict]
        
        # Render remaining widgets in the last row
        if current_row_widgets:
            self._render_widget_batch(current_row_widgets, renderer, global_filters, data_fetcher, use_flexbox=True)
    
    def _render_flexbox_row(self, row_widgets: List[Dict[str, Any]], renderer: callable, 
                           global_filters: Dict[str, Any], data_fetcher: callable):
        """Render a row using flexbox logic with smart wrapping."""
        if not row_widgets:
            return
        
        # Build rows that respect min_width constraints
        current_row_widgets = []
        current_min_width_sum = 0
        
        for widget_dict in row_widgets:
            widget = WidgetConfig.from_dict(widget_dict)
            min_width = widget.min_width
            
            # Check if adding this widget would exceed 12 columns
            if current_min_width_sum + min_width > 12 and current_row_widgets:
                # Render current row
                self._render_widget_batch(current_row_widgets, renderer, global_filters, data_fetcher, use_flexbox=True)
                # Start new row
                current_row_widgets = [widget_dict]
                current_min_width_sum = min_width
            else:
                current_row_widgets.append(widget_dict)
                current_min_width_sum += min_width
        
        # Render remaining widgets
        if current_row_widgets:
            self._render_widget_batch(current_row_widgets, renderer, global_filters, data_fetcher, use_flexbox=True)
    
    def _render_grid_row(self, row_widgets: List[Dict[str, Any]], renderer: callable,
                        global_filters: Dict[str, Any], data_fetcher: callable):
        """Render a row using fixed grid logic (original implementation)."""
        current_row_widgets = []
        current_width = 0
        
        for widget_dict in row_widgets:
            width = widget_dict.get("width", 1)
            
            if current_width + width > 12:
                # Render current batch
                if current_row_widgets:
                    self._render_widget_batch(current_row_widgets, renderer, global_filters, data_fetcher, use_flexbox=False)
                # Start new row
                current_row_widgets = [widget_dict]
                current_width = width
            else:
                current_row_widgets.append(widget_dict)
                current_width += width
        
        # Render remaining widgets
        if current_row_widgets:
            self._render_widget_batch(current_row_widgets, renderer, global_filters, data_fetcher, use_flexbox=False)
    
    def _render_widget_batch(self, widgets: List[Dict[str, Any]], renderer: callable,
                            global_filters: Dict[str, Any], data_fetcher: callable, use_flexbox: bool = True):
        """Render a batch of widgets in columns."""
        if not widgets:
            return
        
        # Calculate widths
        widths = self._calculate_flexbox_widths(widgets, use_flexbox)
        
        # Create columns
        cols = st.columns(widths)
        
        # Render each widget
        for idx, widget_dict in enumerate(widgets):
            if idx < len(cols):
                with cols[idx]:
                    widget = WidgetConfig.from_dict(widget_dict)
                    # Filters are now rendered in the widget renderer when widget is selected
                    # Pass widget-specific filters via renderer
                    renderer(widget, global_filters, data_fetcher)
    
    def clear_layout(self):
        """Clear the current layout."""
        # Force clear - set to empty lists/dicts instead of deleting
        # Deleting keys can cause SessionInfo initialization issues
        try:
            st.session_state.dashboard_layout = []
            st.session_state.widget_positions = {}
        except Exception:
            # If session state isn't initialized yet, just pass
            # It will be initialized properly on next access
            pass

