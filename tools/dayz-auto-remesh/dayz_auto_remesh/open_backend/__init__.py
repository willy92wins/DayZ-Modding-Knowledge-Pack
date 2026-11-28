"""Clean-room open backend for dayz-auto-remesh.

Nothing in this subpackage imports Blender at module import time. The modules
that need ``bpy``/``bmesh`` import them inside their functions so pytest can
collect the pure-Python parts without Blender.
"""
