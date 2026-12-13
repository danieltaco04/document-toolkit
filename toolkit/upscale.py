"""Optional AI upscaling with Real-ESRGAN (heavy: needs PyTorch).

Install with:  pip install -r requirements-upscale.txt
Weights (~65 MB) are downloaded into ./weights on first use.
"""

import io

from PIL import Image


def is_available() -> bool:
    try:
        import torch  # noqa: F401
        from RealESRGAN import RealESRGAN  # noqa: F401
        return True
    except ImportError:
        return False


def upscale(data: bytes, scale: int = 4) -> bytes:
    import torch
    from RealESRGAN import RealESRGAN

    if torch.cuda.is_available():
        device = torch.device("cuda")
    elif torch.backends.mps.is_available():  # Apple Silicon
        device = torch.device("mps")
    else:
        device = torch.device("cpu")

    model = RealESRGAN(device, scale=scale)
    model.load_weights(f"weights/RealESRGAN_x{scale}.pth", download=True)

    image = Image.open(io.BytesIO(data)).convert("RGB")
    result = model.predict(image)

    buf = io.BytesIO()
    result.save(buf, format="PNG")
    return buf.getvalue()
