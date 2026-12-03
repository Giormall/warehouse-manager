"""
Generate Self-Signed SSL Certificate
For HTTPS on local network (camera access in mobile browsers)
"""

import os
import subprocess
import sys

def generate_certificate():
    """Generate self-signed SSL certificate using OpenSSL or Python"""
    
    cert_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cert_file = os.path.join(cert_dir, "cert.pem")
    key_file = os.path.join(cert_dir, "key.pem")
    
    # Check if already exists
    if os.path.exists(cert_file) and os.path.exists(key_file):
        print("Certificate already exists!")
        print(f"  cert.pem: {cert_file}")
        print(f"  key.pem: {key_file}")
        return True
    
    print("Generating self-signed SSL certificate...")
    print()
    
    try:
        # Try using cryptography library (Python)
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.backends import default_backend
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization
        import datetime
        import ipaddress
        
        # Generate key
        print("Generating private key...")
        key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=default_backend()
        )
        
        # Get local IP
        import socket
        hostname = socket.gethostname()
        try:
            local_ip = socket.gethostbyname(hostname)
        except:
            local_ip = "192.168.1.100"
        
        print(f"Local IP: {local_ip}")
        
        # Generate certificate
        print("Generating certificate...")
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "GR"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Greece"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "Thessaloniki"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "My Company"),
            x509.NameAttribute(NameOID.COMMON_NAME, "Warehouse Manager Server"),
        ])
        
        # Build certificate with SAN (Subject Alternative Names)
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime.datetime.utcnow())
            .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=365))
            .add_extension(
                x509.SubjectAlternativeName([
                    x509.DNSName("localhost"),
                    x509.DNSName(hostname),
                    x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
                    x509.IPAddress(ipaddress.IPv4Address(local_ip)),
                ]),
                critical=False,
            )
            .sign(key, hashes.SHA256(), default_backend())
        )
        
        # Write key
        with open(key_file, "wb") as f:
            f.write(key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption()
            ))
        
        # Write certificate
        with open(cert_file, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))
        
        print()
        print("=" * 50)
        print("SUCCESS! Certificate created!")
        print("=" * 50)
        print(f"  cert.pem: {cert_file}")
        print(f"  key.pem: {key_file}")
        print()
        print("Certificate valid for:")
        print(f"  - localhost")
        print(f"  - {hostname}")
        print(f"  - 127.0.0.1")
        print(f"  - {local_ip}")
        print()
        return True
        
    except ImportError:
        print("cryptography library not found. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "cryptography"])
        print("Please run this script again.")
        return False
    except Exception as e:
        print(f"Error: {e}")
        return False


if __name__ == "__main__":
    generate_certificate()
