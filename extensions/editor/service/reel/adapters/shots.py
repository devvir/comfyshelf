"""Shot changes found with PySceneDetect's adaptive detector, which follows the video's own rhythm and so is not fooled
by fast camera moves the way a fixed threshold is."""
from fractions import Fraction

from ..ports import Cancel, Cancelled, Progress

STEP = 2.0  # seconds read between progress reports and cancel checks


class SceneDetectShots:
    def shots(self, location: str, start: Fraction, end: Fraction, sensitivity: float, progress: Progress, cancel: Cancel) -> list[Fraction]:
        from scenedetect import AdaptiveDetector, SceneManager, open_video  # heavy: loaded only when shots are looked for

        video = open_video(location, backend="pyav")
        manager = SceneManager()
        # sensitivity 0..1 -> threshold 6..1.5: the lower the threshold, the subtler the cuts it finds
        manager.add_detector(AdaptiveDetector(adaptive_threshold=6.0 - 4.5 * max(0.0, min(1.0, sensitivity))))
        if start > 0:
            video.seek(float(start))
        span = float(end - start) or 1.0
        while True:
            if cancel.cancelled:
                raise Cancelled()
            at = video.position.seconds
            if at >= float(end):
                break
            read = manager.detect_scenes(video, end_time=min(float(end), at + STEP))
            progress(min(1.0, (video.position.seconds - float(start)) / span))
            if read == 0:
                break
        cuts = [Fraction(scene[0].seconds).limit_denominator(100000) for scene in manager.get_scene_list()[1:]]
        return [c for c in cuts if start < c < end]
