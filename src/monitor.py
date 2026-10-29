from dataclasses import dataclass, field

from calibration.calibrator import Calibrator
from config import CALIBRATION_SECONDS
from detectors.blink_detector import LEFT_EYE, RIGHT_EYE, BlinkDetector, eye_aspect_ratio
from detectors.head_detector import HeadDetector, head_angles
from detectors.shoulder_detector import ShoulderDetector, shoulder_positions
from vision.face_tracker import FaceTracker
from vision.pose_tracker import PoseTracker


@dataclass
class FrameResult:
    # Tudo o que o núcleo descobriu em um frame. Quem usa o núcleo (o main.py
    # com a janela do OpenCV, ou a tela do Streamlit) decide o que mostrar.
    events: list = field(default_factory=list)  # eventos novos neste frame
    calibrating: bool = True   # ainda calibrando quando o frame chegou
    calibrated_now: bool = False  # a calibração terminou neste frame
    face: object = None        # rosto do MediaPipe, ou None
    pose: object = None        # pontos do corpo, ou None
    ear_left: float = None
    ear_right: float = None
    angles: dict = None        # yaw, pitch, roll
    shoulders: tuple = None    # (y esquerdo, y direito, largura), ou None


class Monitor:
    """O núcleo do NeuroVision: recebe frame + timestamp e devolve eventos.

    Não abre janela, não desenha e não grava nada. Por isso serve tanto para
    o main.py quanto para o Streamlit.
    """

    def __init__(self):
        self.face_tracker = FaceTracker()
        self.pose_tracker = PoseTracker()
        self.calibrator = Calibrator(CALIBRATION_SECONDS)
        # Os detectores são criados quando a calibração termina.
        self.blink = None
        self.head = None
        self.shoulder = None

    def process(self, frame, timestamp_ms):
        result = FrameResult(calibrating=not self.calibrator.done)

        # O MediaPipe analisa o frame limpo, antes de qualquer desenho.
        result.face = self.face_tracker.process(frame, timestamp_ms)
        result.pose = self.pose_tracker.process(frame, timestamp_ms)

        height, width = frame.shape[:2]
        if result.pose is not None:
            result.shoulders = shoulder_positions(result.pose, width, height)

        face = result.face
        if face is not None:
            result.ear_left = eye_aspect_ratio(face.landmarks, LEFT_EYE, width, height)
            result.ear_right = eye_aspect_ratio(face.landmarks, RIGHT_EYE, width, height)
            result.angles = head_angles(face.matrix)

            if result.calibrating:
                self.calibrator.update(timestamp_ms, result.ear_left, result.ear_right,
                                       result.angles, result.shoulders)
                if self.calibrator.done:
                    # Cada detector nasce com os valores deste usuário.
                    self.blink = BlinkDetector(self.calibrator.left.open_ear,
                                               self.calibrator.right.open_ear)
                    self.head = HeadDetector(self.calibrator.neutral)
                    self.shoulder = ShoulderDetector(*self.calibrator.shoulder_neutral)
                    result.calibrated_now = True
            else:
                # A cabeça vem primeiro: o resultado dela decide se as
                # piscadas ficam bloqueadas neste frame.
                result.events += self.head.update(timestamp_ms, result.angles)
                blocked = self.head.blocks_blinks(timestamp_ms)
                result.events += self.blink.update(timestamp_ms, result.ear_left,
                                                   result.ear_right, blocked=blocked)

        # Ombros: depois da cabeça, porque também ficam bloqueados quando ela
        # faz um movimento rápido. Rodam com ou sem rosto.
        if result.shoulders is not None and self.shoulder is not None:
            y_left, y_right, shoulder_width = result.shoulders
            blocked = self.head.blocks_blinks(timestamp_ms)
            result.events += self.shoulder.update(timestamp_ms, y_left, y_right,
                                                  shoulder_width, blocked=blocked)
        return result

    def counts(self):
        """Contadores de cada detector, ou None enquanto calibra."""
        if self.blink is None:
            return None
        return {"blink": self.blink.counts, "head": self.head.counts,
                "shoulder": self.shoulder.counts}

    def close(self):
        self.face_tracker.close()
        self.pose_tracker.close()
