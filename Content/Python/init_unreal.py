# Runs automatically when the editor starts with the Beat Marks plugin enabled.
import unreal

try:
    import beat_marks
    beat_marks.startup()
except Exception as e:  # never break editor startup
    unreal.log_error("Beat Marks failed to start: %s" % e)
