from flask import Flask, render_template, request, redirect, url_for, session
import requests
import json
import os
import time

app = Flask(__name__)
app.secret_key = "P9f#3!S0_v@Q1rZ8uK$wL2*eT6bH9mR4"

CLIENT_ID = "2343_4yuns5rze3484c8w8004kk4og0w400w0kcw88oww4ggwk08k4c"
CLIENT_SECRET = "67h6ft8rdnok0wo404wks4oowggsc8w8sg80gcoockc8co0osg"
REDIRECT_URI = "http://localhost:5000/callback"

USERS_FILE = 'users.json'
NFTS_FILE = 'nfts.json'
STATIC_DIR = 'static'


def update_price(nft):
    elapsed_hours = (time.time() - nft.get('timestamp', time.time())) / 3600
    decay_rate = 0.98
    new_price = nft.get('base_price', nft['price']) * (decay_rate ** elapsed_hours)
    nft['current_price'] = max(1, int(new_price))


def load_json(filename):
    if not os.path.exists(filename):
        with open(filename, 'w') as f:
            json.dump({}, f)
    with open(filename, 'r') as f:
        return json.load(f)


def save_json(filename, data):
    with open(filename, 'w') as f:
        json.dump(data, f, indent=4)


@app.route('/login_page', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        session['username'] = request.form['username']
        session['access_token'] = "fake_token_for_testing"
        return redirect(url_for('profile'))
    return render_template('login.html')


@app.route('/login_mintme_redirect')
def login_mintme_redirect():
    url = f"https://www.mintme.com/oauth/v2/authorize?client_id={CLIENT_ID}&response_type=code&redirect_uri={REDIRECT_URI}"
    return redirect(url)


@app.route('/mintme_auth')
def mintme_auth():
    code = request.args.get('code')
    if not code:
        return "اضغط هنا لتسجيل الدخول عبر MintMe: <a href='/login_mintme_redirect'>Login with MintMe</a>"

    token_response = requests.post("https://www.mintme.com/api/v2/oauth/token", data={
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": REDIRECT_URI
    }).json()

    access_token = token_response.get('access_token')
    if not access_token:
        return "فشل الحصول على توكن MintMe"

    session['access_token'] = access_token
    return redirect(url_for('profile'))


@app.route('/callback')
def callback():
    code = request.args.get('code')
    if not code:
        return "حدث خطأ في تسجيل الدخول"

    data = {
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "redirect_uri": REDIRECT_URI,
        "code": code
    }

    response = requests.post("https://www.mintme.com/api/v2/oauth/token", data=data)
    token_data = response.json()

    access_token = token_data.get('access_token')
    if not access_token:
        return "فشل الحصول على التوكن"

    session['access_token'] = access_token

    headers = {"Authorization": f"Bearer {access_token}"}
    user_resp = requests.get("https://www.mintme.com/api/v2/me", headers=headers)
    user_data = user_resp.json()
    session['username'] = user_data.get('username', 'MintMeUser')

    return redirect(url_for('profile'))


@app.route('/login_fake')
def login_fake():
    session['username'] = 'alice'
    session['access_token'] = 'fake_token_for_testing'
    return redirect(url_for('home'))


@app.route('/profile')
def profile():
    if 'access_token' not in session:
        return redirect(url_for('login_mintme_redirect'))

    access_token = session['access_token']
    headers = {"Authorization": f"Bearer {access_token}"}
    resp = requests.get("https://www.mintme.com/api/v2/wallets/balance/SIMPLECOIN", headers=headers)
    balance = resp.json().get('balance', 0)
    return f"رصيدك الحالي من SimpleCoin: {balance}"


@app.route('/')
def home():
    nfts = load_json(NFTS_FILE)
    for nft in nfts.values():
        if not nft.get('sold', False):
            update_price(nft)
    save_json(NFTS_FILE, nfts)
    return render_template('index.html', nfts=nfts)


@app.route('/mint', methods=['GET', 'POST'])
def mint():
    if request.method == 'POST':
        username = request.form['username']
        name = request.form['name']
        price = int(request.form['price'])
        file = request.files['file']

        users = load_json(USERS_FILE)
        nfts = load_json(NFTS_FILE)

        if users.get(username, {"balance": 0})['balance'] < 5:
            return "رصيدك غير كافي لرفع NFT (5 SimpleCoin رسوم)"

        users[username]['balance'] -= 5
        filename = f"{len(nfts)+1}_{file.filename}"
        file.save(os.path.join(STATIC_DIR, filename))

        nft_id = str(len(nfts)+1)
        nfts[nft_id] = {
            "name": name,
            "owner": username,
            "price": price,
            "current_price": price,
            "file": filename,
            "sold": False,
            "timestamp": time.time(),
            "base_price": price
        }

        save_json(USERS_FILE, users)
        save_json(NFTS_FILE, nfts)
        return redirect(url_for('home'))

    return render_template('mint.html')


@app.route('/buy/<nft_id>/<buyer>')
def buy(nft_id, buyer):
    users = load_json(USERS_FILE)
    nfts = load_json(NFTS_FILE)

    nft = nfts.get(nft_id)
    if not nft or nft.get('sold'):
        return "NFT غير متوفر"

    nft_price = nft.get('current_price', nft['price'])
    if users[buyer]['balance'] < nft_price:
        return "رصيدك غير كافي"

    users[buyer]['balance'] -= nft_price
    users[nft['owner']]['balance'] += nft_price
    nft['owner'] = buyer
    nft['sold'] = True

    save_json(USERS_FILE, users)
    save_json(NFTS_FILE, nfts)
    return redirect(url_for('home'))


if __name__ == '__main__':
    app.run(port=5000)
