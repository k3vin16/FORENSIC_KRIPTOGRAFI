import os
import json
import base64
from Crypto.Cipher import AES
from Crypto.PublicKey import RSA
from Crypto.Signature import pkcs1_15
from Crypto.Hash import SHA256
from Crypto.Util.Padding import pad, unpad

# Gunakan /tmp jika berjalan di Vercel agar tidak error Read-Only File System
if os.environ.get("VERCEL"):
    BASE_TMP = "/tmp"
    KEYS_DIR = os.path.join(BASE_TMP, "keys")
    NETWORK_DIR = os.path.join(BASE_TMP, "network")
else:
    KEYS_DIR = "keys"
    NETWORK_DIR = "network"

PACKET_FILE = os.path.join(NETWORK_DIR, "packet_in_transit.json")

def init_system():
    """Membuat folder dan kunci kriptografi jika belum tersedia"""
    os.makedirs(KEYS_DIR, exist_ok=True)
    os.makedirs(NETWORK_DIR, exist_ok=True)
    if not os.path.exists(os.path.join(KEYS_DIR, "police_private.pem")):
        generate_all_keys()

def generate_all_keys():
    """Menghasilkan kunci RSA (2048-bit) dan AES (128-bit / 16 bytes)"""
    # 1. Generate Kunci RSA Resmi Kepolisian
    key = RSA.generate(2048)
    with open(os.path.join(KEYS_DIR, "police_private.pem"), "wb") as f:
        f.write(key.export_key())
    with open(os.path.join(KEYS_DIR, "police_public.pem"), "wb") as f:
        f.write(key.publickey().export_key())

    # 2. Generate Kunci RSA Palsu milik Hacker (untuk simulasi pengirim palsu)
    fake_key = RSA.generate(2048)
    with open(os.path.join(KEYS_DIR, "hacker_private.pem"), "wb") as f:
        f.write(fake_key.export_key())

    # 3. Generate Kunci Simetris AES 128-bit
    aes_key = os.urandom(16)
    with open(os.path.join(KEYS_DIR, "aes_secret.key"), "wb") as f:
        f.write(aes_key)


def get_keys_info():
    """Membaca informasi kunci publik untuk antarmuka web."""
    init_system()

    with open(os.path.join(KEYS_DIR, "police_public.pem"), "r") as f:
        pub = f.read()

    return {
        "public_key": pub
    }


def create_secure_packet(data_dict):
    """SISI PENGIRIM: Membuat Hash SHA-256, Signature RSA, dan Enkripsi AES"""
    init_system()
    plaintext = json.dumps(data_dict, indent=2)

    # 1. HASHING (SHA-256) untuk menjaga integritas data
    hash_obj = SHA256.new(plaintext.encode('utf-8'))
    hash_hex = hash_obj.hexdigest()

    # 2. DIGITAL SIGNATURE (RSA) menggunakan Private Key Kepolisian
    with open(os.path.join(KEYS_DIR, "police_private.pem"), "rb") as f:
        private_key = RSA.import_key(f.read())
    signature = pkcs1_15.new(private_key).sign(hash_obj)
    signature_b64 = base64.b64encode(signature).decode('utf-8')

    # 3. ENKRIPSI (AES-128 Mode CBC) untuk menjaga kerahasiaan data
    with open(os.path.join(KEYS_DIR, "aes_secret.key"), "rb") as f:
        aes_key = f.read()
    cipher_aes = AES.new(aes_key, AES.MODE_CBC)
    ciphertext_bytes = cipher_aes.encrypt(pad(plaintext.encode('utf-8'), AES.block_size))
    iv_b64 = base64.b64encode(cipher_aes.iv).decode('utf-8')
    ciphertext_b64 = base64.b64encode(ciphertext_bytes).decode('utf-8')

    # Menyimpan paket ke dalam simulasi jaringan
    packet = {
        "ciphertext": ciphertext_b64,
        "iv": iv_b64,
        "signature": signature_b64,
        "sender_hash_log": hash_hex,
        "attack_log": "Normal (Tidak ada intervensi di jaringan)",
        "tampered_plaintext": None,
        "attack_scenario": "normal",
        "original_ciphertext": ciphertext_b64,
        "original_signature": signature_b64
    }
    with open(PACKET_FILE, "w") as f:
        json.dump(packet, f, indent=4)

    return packet, plaintext

def load_packet():
    """Membaca paket yang sedang berada di jaringan"""
    if not os.path.exists(PACKET_FILE):
        return None
    with open(PACKET_FILE, "r") as f:
        return json.load(f)

def simulate_network_attack(scenario):
    """SIMULATOR JARINGAN: Menyabotase paket untuk pengujian skenario tidak valid"""
    packet = load_packet()
    if not packet:
        return False

    # Kembalikan paket ke kondisi asli dulu agar tiap skenario berdiri sendiri
    if packet.get("original_ciphertext"):
        packet["ciphertext"] = packet["original_ciphertext"]
        packet["signature"] = packet["original_signature"]
        packet["tampered_plaintext"] = None

    with open(os.path.join(KEYS_DIR, "aes_secret.key"), "rb") as f:
        aes_key = f.read()

    # Buka data asli terlebih dahulu untuk keperluan simulasi
    try:
        cipher = AES.new(aes_key, AES.MODE_CBC, base64.b64decode(packet["iv"]))
        pt_bytes = unpad(cipher.decrypt(base64.b64decode(packet["ciphertext"])), AES.block_size)
        original_data = json.loads(pt_bytes.decode('utf-8'))
    except Exception:
        original_data = None

    if scenario == "normal":
        packet["tampered_plaintext"] = None
        packet["attack_log"] = "Normal (Paket diteruskan dengan aman tanpa perubahan)"

    elif scenario == "modify_data" and original_data:
        # Skenario 1: Mengubah isi data korban tanpa memiliki Private Key Kepolisian
        original_data["nama_korban"] = "SANTOSO (DATA TELAH DIMANIPULASI HACKER)"
        original_data["jenis_kasus"] = "Kasus Ditutup / Bukti Dihilangkan"
        packet["tampered_plaintext"] = json.dumps(original_data, indent=2)
        packet["attack_log"] = "Skenario 1: Manipulasi Isi Data (Uji Integritas SHA-256)"

    elif scenario == "fake_signature" and original_data:
        # Skenario 2: Menandatangani dengan Kunci Privat RSA Palsu milik Hacker
        pt_str = json.dumps(original_data, indent=2)
        h_obj = SHA256.new(pt_str.encode('utf-8'))
        with open(os.path.join(KEYS_DIR, "hacker_private.pem"), "rb") as f:
            hacker_key = RSA.import_key(f.read())
        fake_sig = pkcs1_15.new(hacker_key).sign(h_obj)
        packet["signature"] = base64.b64encode(fake_sig).decode('utf-8')
        packet["tampered_plaintext"] = None
        packet["attack_log"] = "Skenario 2: Pemalsuan Tanda Tangan Digital (Uji Otentikasi RSA)"

    elif scenario == "corrupt_cipher":
        # Skenario 3: Merusak susunan byte Ciphertext AES di tengah jalan
        raw_cipher = bytearray(base64.b64decode(packet["ciphertext"]))
        raw_cipher[0] = raw_cipher[0] ^ 0xFF  # Membalikkan bit pertama
        packet["ciphertext"] = base64.b64encode(bytes(raw_cipher)).decode('utf-8')
        packet["tampered_plaintext"] = None
        packet["attack_log"] = "Skenario 3: Kerusakan Ciphertext di Jaringan (Uji Dekripsi AES)"

    packet["attack_scenario"] = scenario
    with open(PACKET_FILE, "w") as f:
        json.dump(packet, f, indent=4)
    return True

def verify_and_decrypt_packet():
    """SISI PENERIMA (RS): Mendekripsi AES, menghitung Hash SHA-256, dan memverifikasi RSA"""
    packet = load_packet()
    if not packet:
        return None

    with open(os.path.join(KEYS_DIR, "aes_secret.key"), "rb") as f:
        aes_key = f.read()
    with open(os.path.join(KEYS_DIR, "police_public.pem"), "rb") as f:
        public_key = RSA.import_key(f.read())

    result = {
        "packet": packet,
        "aes_ok": False,
        "hash_match": False,
        "rsa_ok": False,
        "decrypted_text": "",
        "parsed_data": None,
        "calculated_hash": "-",
        "error_reason": "",
        "original_text": "",
        "original_data": None,
        "cipher_diff_bytes": 0
    }

    # 0. DATA PEMBANDING (isi & ciphertext asli sebelum diserang), hanya untuk penjelasan di antarmuka
    orig_ct = packet.get("original_ciphertext")
    if orig_ct:
        a = base64.b64decode(orig_ct)
        b = base64.b64decode(packet["ciphertext"])
        result["cipher_diff_bytes"] = sum(1 for x, y in zip(a, b) if x != y) + abs(len(a) - len(b))
        try:
            c0 = AES.new(aes_key, AES.MODE_CBC, base64.b64decode(packet["iv"]))
            result["original_text"] = unpad(c0.decrypt(a), AES.block_size).decode('utf-8')
            result["original_data"] = json.loads(result["original_text"])
        except Exception:
            pass

    # 1. PROSES DEKRIPSI AES
    try:
        cipher = AES.new(aes_key, AES.MODE_CBC, base64.b64decode(packet["iv"]))
        decrypted_bytes = unpad(cipher.decrypt(base64.b64decode(packet["ciphertext"])), AES.block_size)
        decrypted_str = decrypted_bytes.decode('utf-8')

        # Jika skenario manipulasi data aktif, gunakan teks yang sudah disabotase
        if packet.get("tampered_plaintext"):
            decrypted_str = packet["tampered_plaintext"]

        result["aes_ok"] = True
        result["decrypted_text"] = decrypted_str
        result["parsed_data"] = json.loads(decrypted_str)
    except Exception as e:
        result["aes_ok"] = False
        result["error_reason"] = f"Dekripsi AES Gagal! Struktur Ciphertext rusak atau kunci tidak sesuai. ({str(e)})"
        return result

    # 2. HITUNG ULANG HASH SHA-256 DARI DATA YANG DITERIMA
    hash_obj = SHA256.new(result["decrypted_text"].encode('utf-8'))
    result["calculated_hash"] = hash_obj.hexdigest()
    result["hash_match"] = (result["calculated_hash"] == packet["sender_hash_log"])

    # 3. VERIFIKASI TANDA TANGAN RSA MENGGUNAKAN PUBLIC KEY KEPOLISIAN
    try:
        pkcs1_15.new(public_key).verify(hash_obj, base64.b64decode(packet["signature"]))
        result["rsa_ok"] = True
    except (ValueError, TypeError):
        result["rsa_ok"] = False
        if not result["hash_match"]:
            result["error_reason"] = "INTEGRITAS GAGAL: Isi dokumen telah diubah setelah ditandatangani (Hash SHA-256 tidak cocok)!"
        else:
            result["error_reason"] = "OTENTIKASI GAGAL: Tanda tangan digital RSA palsu! Dokumen ini tidak berasal dari Penyidik Kepolisian yang sah."

    return result