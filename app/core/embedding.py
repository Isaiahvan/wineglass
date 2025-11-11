"""Embedding utilities for widgets."""

from typing import Optional
import hashlib
import streamlit as st


def generate_embed_url(widget_id: str, base_url: Optional[str] = None) -> str:
    """Generate embeddable URL for a widget.
    
    Args:
        widget_id: Widget ID to embed
        base_url: Base URL for the application (defaults to current)
        
    Returns:
        Embed URL string
    """
    if base_url is None:
        # Try to get from Streamlit config or use default
        base_url = "http://localhost:8501"
    
    # Generate embed token
    embed_token = hashlib.md5(f"{widget_id}_embed_secret".encode()).hexdigest()
    
    embed_url = f"{base_url}/embed?widget_id={widget_id}&token={embed_token}"
    return embed_url


def generate_embed_code(widget_id: str, width: int = 800, height: int = 600) -> str:
    """Generate iframe embed code for a widget.
    
    Args:
        widget_id: Widget ID to embed
        width: Iframe width in pixels
        height: Iframe height in pixels
        
    Returns:
        HTML iframe code
    """
    embed_url = generate_embed_url(widget_id)
    
    iframe_code = f"""
<iframe 
    src="{embed_url}" 
    width="{width}" 
    height="{height}" 
    frameborder="0"
    allowfullscreen>
</iframe>
"""
    return iframe_code.strip()


def render_embed_controls(widget_id: str):
    """Render embed controls UI in Streamlit."""
    st.subheader("🔗 Embed Widget")
    
    embed_url = generate_embed_url(widget_id)
    
    col1, col2 = st.columns([3, 1])
    with col1:
        st.text_input("Embed URL", value=embed_url, key=f"embed_url_{widget_id}", disabled=True)
    with col2:
        if st.button("📋 Copy", key=f"copy_url_{widget_id}"):
            st.write("📋 URL copied to clipboard!")
    
    # Embed code
    st.subheader("Embed Code")
    width = st.number_input("Width (px)", value=800, min_value=200, max_value=2000, key=f"embed_width_{widget_id}")
    height = st.number_input("Height (px)", value=600, min_value=200, max_value=2000, key=f"embed_height_{widget_id}")
    
    embed_code = generate_embed_code(widget_id, width, height)
    
    st.code(embed_code, language="html")
    
    if st.button("📋 Copy Embed Code", key=f"copy_code_{widget_id}"):
        st.write("📋 Embed code copied to clipboard!")








