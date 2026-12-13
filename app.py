from flask import Flask, render_template, request, redirect, url_for, flash
from datetime import datetime
import crypto_engine

app = Flask(__name__)
app.secret_key = "kriptografi_secret_key_spv"

# Inisialisasi kunci saat aplikasi dijalankan
crypto_engine.init_system()

@app.context_processor
def inject_keys():
    """Menyediakan informasi kunci di seluruh halaman (untuk tombol Lihat Kunci)"""
    return dict(keys_info=crypto_engine.get_keys_info())

@app.route('/')
def home():
    return redirect(url_for('police_portal'))

@app.route('/regenerate-keys', methods=['POST'])
def regenerate_keys():
    crypto_engine.generate_all_keys()
    flash("Pasangan Kunci RSA-2048 dan AES-128 baru berhasil dibuat ulang!", "info")
    return redirect(request.referrer or url_for('police_portal'))

# 1. PORTAL PENGIRIM: KEPOLISIAN
@app.route('/police', methods=['GET', 'POST'])
def police_portal():
    if request.method == 'POST':
        data_spv = {
            "id_spv": request.form.get('id_spv'),
            "nrp_penyidik": request.form.get('nrp_penyidik'),
            "nama_penyidik": request.form.get('nama_penyidik'),
            "nik_korban": request.form.get('nik_korban'),
            "nama_korban": request.form.get('nama_korban'),
            "ttl_korban": request.form.get('ttl_korban'),
            "jenis_kasus": request.form.get('jenis_kasus'),
            "kronologi_singkat": request.form.get('kronologi_singkat'),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        packet, plaintext = crypto_engine.create_secure_packet(data_spv)
        flash("Paket SPV berhasil dienkripsi, ditandatangani, dan dikirim ke jaringan!", "success")
        return render_template('police_sender.html', packet=packet, plaintext=plaintext, sent=True)

    return render_template('police_sender.html', sent=False)

# 2. PORTAL JARINGAN & SIMULASI SERANGAN (MITM)
@app.route('/network', methods=['GET', 'POST'])
def network_portal():
    if request.method == 'POST':
        scenario = request.form.get('scenario')
        crypto_engine.simulate_network_attack(scenario)
        if scenario == "normal":
            flash("Skenario Normal diterapkan: Paket diteruskan ke Rumah Sakit tanpa perubahan.", "success")
        else:
            flash("Skenario Serangan diaktifkan! Paket di jaringan telah dimanipulasi.", "danger")
        return redirect(url_for('network_portal'))

    packet = crypto_engine.load_packet()
    return render_template('network_mitm.html', packet=packet)

# 3. PORTAL PENERIMA: RUMAH SAKIT
@app.route('/hospital', methods=['GET', 'POST'])
def hospital_portal():
    packet = crypto_engine.load_packet()
    verification_result = None
    if request.method == 'POST':
        verification_result = crypto_engine.verify_and_decrypt_packet()
    return render_template('hospital_receiver.html', packet=packet, result=verification_result)

if __name__ == '__main__':
    app.run(debug=True)