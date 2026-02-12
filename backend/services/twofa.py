import pyotp
import qrcode
import io
import base64


class TOTPService:
    """Service for handling TOTP-based two-factor authentication"""

    @staticmethod
    def generate_secret():
        """Generate a new TOTP secret"""
        return pyotp.random_base32()

    @staticmethod
    def verify_totp(secret, token):
        """Verify a TOTP token against a secret"""
        if not secret or not token:
            return False

        totp = pyotp.TOTP(secret)
        return totp.verify(token)

    @staticmethod
    def get_totp_uri(secret, username, issuer="Knock Doorbell"):
        """Generate a TOTP URI for QR code generation"""
        totp = pyotp.TOTP(secret)
        return totp.provisioning_uri(name=username, issuer_name=issuer)

    @staticmethod
    def generate_qr_code(secret, username, issuer="Knock Doorbell"):
        """Generate a QR code for the TOTP secret"""
        uri = TOTPService.get_totp_uri(secret, username, issuer)

        # Create QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(uri)
        qr.make(fit=True)

        # Create an image from the QR code
        img = qr.make_image(fill_color="black", back_color="white")

        # Convert the image to a base64 string
        buffered = io.BytesIO()
        img.save(buffered)
        img_str = base64.b64encode(buffered.getvalue()).decode()

        return f"data:image/png;base64,{img_str}"
