"""
HTTPS pro webové rozhraní Domácího Hubu.

Prohlížeče povolí instalaci webu jako aplikace (PWA, service worker) jen přes
HTTPS s důvěryhodným certifikátem. Hub si proto vyrobí vlastní místní
certifikační autoritu (CA) a jí podepíše certifikát serveru pro adresy tohoto
počítače. CA se jednou nainstaluje do telefonu (web ji nabízí ke stažení na
/hub-ca.crt) a od té doby telefon hubu věří.

Soubory jsou ve složce certs/ (není na GitHubu):
  hub-ca.crt, hub-ca.key   místní CA, platí 10 let; při kopírování hubu na jiné
                           PC se přenese s ním, takže telefon věří i tomu
  server.crt, server.key   certifikát serveru; obnoví se sám, když se změní
                           adresa počítače nebo se blíží konec platnosti

Bezpečnost: CA smí podepisovat jen místní adresy (viz _PERMITTED_NETS) a jména
localhost / *.local – i kdyby někdo získal hub-ca.key, nemůže se s ním vydávat
za weby na internetu. Soubor hub-ca.key přesto nikomu nedávej.

Vyžaduje balíček cryptography (pip install cryptography). Bez něj je
AVAILABLE False a hub běží dál jen přes HTTP.
"""

import ipaddress
import os
import re
import socket
import ssl
import sys
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer

try:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    AVAILABLE = True
except ImportError:
    AVAILABLE = False

_BASE_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                            else os.path.abspath(__file__))
CERTS_DIR   = os.path.join(_BASE_DIR, "certs")
CA_CERT     = os.path.join(CERTS_DIR, "hub-ca.crt")
CA_KEY      = os.path.join(CERTS_DIR, "hub-ca.key")
SERVER_CERT = os.path.join(CERTS_DIR, "server.crt")
SERVER_KEY  = os.path.join(CERTS_DIR, "server.key")

CA_DAYS = 3650
# Certifikát serveru nejvýš 397 dní – delší Apple ani Chrome nepřijmou.
SERVER_DAYS = 397
RENEW_BEFORE_DAYS = 30

# Sítě, pro které smí CA vydávat certifikáty: domácí rozsahy, localhost,
# link-local a 100.64/10 (Tailscale apod.).
_PERMITTED_NETS = [ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8",
    "169.254.0.0/16", "100.64.0.0/10")]
_PERMITTED_DNS = ["localhost", "local"]     # "local" pokrývá i jména typu pocitac.local


def local_hosts(primary_ip: str = "") -> list:
    """Adresy a jména tohoto počítače, pro která má certifikát serveru platit."""
    ips = {"127.0.0.1"}
    if primary_ip:
        ips.add(primary_ip)
    hostname = socket.gethostname()
    try:
        ips.update(socket.gethostbyname_ex(hostname)[2])
    except OSError:
        pass
    hosts = []
    for ip in sorted(ips):
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if any(addr in net for net in _PERMITTED_NETS):
            hosts.append(ip)
    hosts.append("localhost")
    if re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?", hostname):
        hosts.append(f"{hostname.lower()}.local")
    return hosts


def _now():
    return datetime.now(timezone.utc)


def _expires(cert):
    try:
        return cert.not_valid_after_utc
    except AttributeError:      # cryptography < 42
        return cert.not_valid_after.replace(tzinfo=timezone.utc)


def _write_key(path, key):
    with open(path, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM,
                                  serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()))


def _write_cert(path, cert):
    with open(path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))


def _load_cert(path):
    with open(path, "rb") as f:
        return x509.load_pem_x509_certificate(f.read())


def _load_key(path):
    with open(path, "rb") as f:
        return serialization.load_pem_private_key(f.read(), password=None)


def _key_usage(**on):
    flags = dict(digital_signature=False, content_commitment=False, key_encipherment=False,
                 data_encipherment=False, key_agreement=False, key_cert_sign=False,
                 crl_sign=False, encipher_only=False, decipher_only=False)
    flags.update(on)
    return x509.KeyUsage(**flags)


def _ensure_ca():
    """Načte místní CA, nebo ji vytvoří. Vrací (certifikát, klíč)."""
    try:
        cert, key = _load_cert(CA_CERT), _load_key(CA_KEY)
        if _expires(cert) > _now() + timedelta(days=RENEW_BEFORE_DAYS):
            return cert, key
    except (OSError, ValueError):
        pass

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Domácí Hub"),
                      x509.NameAttribute(NameOID.COMMON_NAME, "Domácí Hub – místní CA")])
    now = _now()
    permitted = ([x509.IPAddress(net) for net in _PERMITTED_NETS]
                 + [x509.DNSName(d) for d in _PERMITTED_DNS])
    cert = (x509.CertificateBuilder()
            .subject_name(name).issuer_name(name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1))
            .not_valid_after(now + timedelta(days=CA_DAYS))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(_key_usage(digital_signature=True, key_cert_sign=True, crl_sign=True),
                           critical=True)
            .add_extension(x509.NameConstraints(permitted_subtrees=permitted,
                                                excluded_subtrees=None), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),
                           critical=False)
            .sign(key, hashes.SHA256()))
    os.makedirs(CERTS_DIR, exist_ok=True)
    _write_key(CA_KEY, key)
    _write_cert(CA_CERT, cert)
    return cert, key


def _san_hosts(cert) -> set:
    try:
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        return set()
    return ({str(ip) for ip in san.get_values_for_type(x509.IPAddress)}
            | set(san.get_values_for_type(x509.DNSName)))


def _server_cert_ok(ca_cert, hosts) -> bool:
    """Stávající certifikát serveru jde použít: je od naší CA, pro stejné adresy a ještě platí."""
    try:
        cert = _load_cert(SERVER_CERT)
        _load_key(SERVER_KEY)
        aki = cert.extensions.get_extension_for_class(x509.AuthorityKeyIdentifier).value
        ski = ca_cert.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value
    except (OSError, ValueError, x509.ExtensionNotFound):
        return False
    return (aki.key_identifier == ski.digest
            and _san_hosts(cert) == set(hosts)
            and _expires(cert) > _now() + timedelta(days=RENEW_BEFORE_DAYS))


def ensure_certs(hosts: list) -> None:
    """Zajistí CA a platný certifikát serveru pro dané adresy (IP i jména)."""
    if not AVAILABLE:
        raise RuntimeError("Chybí balíček cryptography (pip install cryptography).")
    ca_cert, ca_key = _ensure_ca()
    if _server_cert_ok(ca_cert, hosts):
        return

    names = []
    for host in hosts:
        try:
            names.append(x509.IPAddress(ipaddress.ip_address(host)))
        except ValueError:
            names.append(x509.DNSName(host))
    key = ec.generate_private_key(ec.SECP256R1())
    now = _now()
    cert = (x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Domácí Hub")]))
            .issuer_name(ca_cert.subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1))
            .not_valid_after(now + timedelta(days=SERVER_DAYS))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(_key_usage(digital_signature=True), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.SubjectAlternativeName(names), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
                           critical=False)
            .sign(ca_key, hashes.SHA256()))
    _write_key(SERVER_KEY, key)
    _write_cert(SERVER_CERT, cert)


def ca_cert_pem():
    """Obsah certifikátu CA ke stažení do telefonu (veřejná část), nebo None."""
    try:
        with open(CA_CERT, "rb") as f:
            return f.read()
    except OSError:
        return None


class TLSServer(ThreadingHTTPServer):
    """HTTP server přes TLS. Handshake běží až ve vlákně požadavku, takže klient,
    který spojení otevře a mlčí, neblokuje ostatní."""
    daemon_threads = True
    HANDSHAKE_TIMEOUT = 10

    def __init__(self, address, handler, cert_file=SERVER_CERT, key_file=SERVER_KEY):
        super().__init__(address, handler)
        self._ssl = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self._ssl.load_cert_chain(cert_file, key_file)

    def process_request_thread(self, request, client_address):
        try:
            request.settimeout(self.HANDSHAKE_TIMEOUT)
            request = self._ssl.wrap_socket(request, server_side=True)
            request.settimeout(None)
        except (OSError, ssl.SSLError):
            # Např. telefon, který CA ještě nemá a spojení odmítne.
            self.shutdown_request(request)
            return
        super().process_request_thread(request, client_address)
