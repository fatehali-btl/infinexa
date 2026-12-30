"""Passwords and keys that people write in ordinary sentences, and ordinary sentences that only look alike."""

import time

import pytest

from infinexa.kernel.redaction import clean


@pytest.mark.parametrize(
    ('text', 'secret'),
    [
        ('My password is hunter2go', 'hunter2go'),
        ('the password for the shop is "S3cret!x" and it stays', 'S3cret!x'),
        ('PIN code 4711', '4711'),
        ('my pin is 12345.', '12345'),
        ('the api key for the shop is 9f8a7b6c5d', '9f8a7b6c5d'),
        ('API key: abcdefgh', 'abcdefgh'),
        ('mera password hunter2go hai', 'hunter2go'),
        ('The passphrase was correct4horse', 'correct4horse'),
        ('password is 4711', '4711'),
        ('my password is: Winter-77-Elk', 'Winter'),
        ('password is "Winter 77 Elk"', 'Elk'),
        ('The password has been changed to Winter77', 'Winter77'),
        ('I changed the password to Winter77', 'Winter77'),
        ('passcode: abcd', 'abcd'),
        ('Kennwort: abcd', 'abcd'),
        ('password for the shop at example.org is Winter77', 'Winter77'),
        ('the PIN for the door is 4711', '4711'),
        ('PIN is: 4711', '4711'),
        ('My PIN is 123456', '123456'),
    ],
)
def test_a_secret_in_a_sentence_is_taken_out(text, secret):
    assert secret not in clean(text)
    assert '[hidden]' in clean(text)


@pytest.mark.parametrize(
    'text',
    [
        'The password is required for every new person',
        'Send the password reset report every day at 9',
        'The password is at least 8 characters long',
        'Our office has the PIN code 400001 in Mumbai',
        'The token limit is 128000 for this model',
        'Pin 3 messages in this chat',
        'Pin 2024 budget to the dashboard.',
        'The limit of tokens is 100000 a day.',
        'Max tokens are 8192',
        'Cookies are 12.50 euros a box.',
        'The authorization for the trip is 2024-05-01',
        'Bowling pin: 45000 pieces',
        'Connector pin 1234',
        'Add the column api key, column2 and the total',
        'Send the password form to everybody in room 12',
        'The secret of the recipe is 200 grams of butter',
        'The key is under the mat at house 22',
        'Remind me 14 days before the invoice is due',
    ],
)
def test_ordinary_sentences_stay(text):
    assert clean(text) == text


def test_what_stands_after_the_secret_stays():
    assert clean('the password for the shop is S3cret4x and backups go to D:/Backup').endswith(' and backups go to D:/Backup')


@pytest.mark.parametrize(
    'text',
    [
        'password for ' * 8000,
        'pin ' * 20000,
        'my pin for ' * 8000,
        'change the password ' * 5000,
        'set ' * 20000,
        'password is ' * 8000,
        'password for ' + 'a ' * 40000,
        'pin' + ' ' * 60000,
        '\n' * 120000,
        '\n\t' * 40000,
    ],
)
def test_a_long_text_takes_no_long_time(text):
    begin = time.perf_counter()
    clean(text)
    assert time.perf_counter() - begin < 2


@pytest.mark.parametrize(
    ('said', 'secret'),
    [
        ('The admin password on the server is Adm1nPw!', 'Adm1nPw'),
        ('the root password on db is now S3cretValue99', 'S3cretValue99'),
        ('पासवर्ड है Delhi@2024', 'Delhi@2024'),
        ('my pwd is Kx9!mmQ2', 'Kx9!mmQ2'),
        ('password of Bob: B0bPassw!rd', 'B0bPassw!rd'),
        ('password for jira (prod) = J1ra-Pass', 'J1ra-Pass'),
        ('use Tr0ub4dor&3 as the password', 'Tr0ub4dor'),
        ('The passwords are Alpha123! and Beta456!', 'Beta456'),
        ('postgres://admin:S3cr3tPw@db.local:5432/x', 'S3cr3tPw'),
        ('login admin / Passw0rd!23', 'Passw0rd'),
        ('The pass is Kx9!mmQ2', 'Kx9!mmQ2'),
        ('my ATM pin: 5566', '5566'),
        ('curl -u admin:Pa55word9 https://example.com', 'Pa55word9'),
    ],
)
def test_more_ways_of_saying_a_password(said, secret):
    assert secret not in clean(said)


@pytest.mark.parametrize(
    'said',
    [
        'The pass is valid until 2027.',
        'Use SHA256 to store the file.',
        'The passwords are at least 8 characters long.',
        'git log -u HEAD:README.md is not a sign-in',
        'The login page / Settings 2.0 is new.',
        'See postgres://db.local:5432/shop for the data.',
    ],
)
def test_ordinary_sentences_stay_beside_the_new_ways(said):
    assert clean(said) == said


@pytest.mark.parametrize(
    ('said', 'secret'),
    [
        # English
        ('Password (admin): Winter-77-Elk', 'Winter'),
        ('Secret value: q8Zr2mLk99', 'q8Zr2mLk99'),
        ('API key (test) = 9f8a7b6c5d', '9f8a7b6c5d'),
        ('The password (admin) is Winter77', 'Winter77'),
        # Hindi
        ('मेरा पासवर्ड Winter77 है', 'Winter77'),
        ('पासवर्ड: abcdefgh', 'abcdefgh'),
        ('पासवर्ड (एडमिन): Winter77', 'Winter77'),
        ('एपीआई कुंजी है 9f8a7b6c5d', '9f8a7b6c5d'),
        ('टोकन 9f8a7b6c5d', '9f8a7b6c5d'),
        ('API की है 9f8a7b6c5d', '9f8a7b6c5d'),
        # Gujarati
        ('મારો પાસવર્ડ Winter77 છે', 'Winter77'),
        ('પાસવર્ડ છે Winter@2024', 'Winter@2024'),
        ('પાસવર્ડ: abcdefgh', 'abcdefgh'),
        ('API કી: 9f8a7b6c5d', '9f8a7b6c5d'),
        ('ટોકન 9f8a7b6c5d છે', '9f8a7b6c5d'),
        # Japanese
        ('パスワードはWinter77です', 'Winter77'),
        ('私のパスワードは「Winter 77 Elk」です', 'Elk'),
        ('パスワード：abcdefgh', 'abcdefgh'),
        ('パスワード（管理者）：Winter77', 'Winter77'),
        ('APIキーは9f8a7b6c5dです', '9f8a7b6c5d'),
        ('アクセストークン: 9f8a7b6c5d', '9f8a7b6c5d'),
        # An English label inside a sentence of another language
        ('મારો password છે Winter77', 'Winter77'),
        ('私のpasswordはWinter77です', 'Winter77'),
    ],
)
def test_a_labelled_secret_is_taken_out_in_other_languages(said, secret):
    assert secret not in clean(said)
    assert '[hidden]' in clean(said)


@pytest.mark.parametrize(
    'said',
    [
        # English
        'The password (see the handbook) is required.',
        'The secret value of teamwork is trust.',
        'Password reset report: 2024 summary',
        # Hindi
        'पासवर्ड रीसेट करने की रिपोर्ट हर दिन 9 बजे भेजें',
        'पासवर्ड कम से कम 8 अक्षरों का होना चाहिए',
        'टोकन की सीमा 128000 है',
        'पासवर्ड: मार्टा से पूछें',
        'API की सीमा 100000 है',
        'API की OAuth2.0 सेटिंग जाँचें',
        # Gujarati
        'પાસવર્ડ ઓછામાં ઓછા 8 અક્ષરનો હોવો જોઈએ',
        'પાસવર્ડ રીસેટનો રિપોર્ટ રોજ 9 વાગ્યે મોકલો',
        'ટોકનની મર્યાદા 128000 છે',
        # Japanese
        'パスワードは8文字以上にしてください',
        'パスワードの有効期限は2024年までです',
        'パスワードを毎朝9時に確認してください',
        'トークンの上限は128000です',
        'パスワードは「アカウント設定」から変更できます',
        'パスワード：担当者に聞いてください',
    ],
)
def test_ordinary_sentences_of_other_languages_stay(said):
    assert clean(said) == said


@pytest.mark.parametrize(
    'text',
    [
        'パスワード' * 20000,
        'パスワードは' + ' ' * 60000,
        'password (' * 8000,
        'password' + ' ' * 60000 + 'x',
        'token ' * 20000,
        'पासवर्ड (' * 8000,
    ],
)
def test_a_long_text_with_labels_takes_no_long_time(text):
    begin = time.perf_counter()
    clean(text)
    assert time.perf_counter() - begin < 2


@pytest.mark.parametrize(
    ('said', 'secret'),
    [
        ('પાસવર્ડ છે: Winter77', 'Winter77'),
        ('パスワードは：Winter77', 'Winter77'),
        ('टोकन है: q8Zr2mLk99', 'q8Zr2mLk99'),
        ('APIキー: "q8Zr2mLk99"', 'q8Zr2mLk99'),
        ('{"トークン": "q8Zr2mLk99"}', 'q8Zr2mLk99'),
        ('トークン「q8Zr2mLk99」', 'q8Zr2mLk99'),
        ('API キー: q8Zr2mLk99', 'q8Zr2mLk99'),
        ('मेरा पासवर्ड 48291735 है', '48291735'),
        ('પાસવર્ડ 48291735 છે', '48291735'),
        ('パスワードは482913です', '482913'),
        ('Secret value is q8Zr2mLk99', 'q8Zr2mLk99'),
        ('Secret value q8Zr2mLk99', 'q8Zr2mLk99'),
        ('Secret key: Winter@77x', 'Winter'),
        ('Client secret value is Winter@77x', 'Winter'),
        ('Password - Winter@77x', 'Winter'),
        ('Password → Winter@77x', 'Winter'),
        ('पासवर्ड यह है: Winter@77x', 'Winter'),
        ('पासवर्ड तो Winter@77x है', 'Winter'),
        ('पासकोड Winter@77x है', 'Winter'),
        ('गुप्त कुंजी: Winter@77x', 'Winter'),
        ('પાસવર્ડ નીચે મુજબ છે Winter@77x', 'Winter'),
        ('સીક્રેટ: Winter@77x', 'Winter'),
        ('パスワードはこれです：Winter@77x', 'Winter'),
        ('【パスワード】Winter@77x', 'Winter'),
        ('私のパスワードは、Winter@77xです', 'Winter'),
        ('パスワードis Winter@77x', 'Winter'),
        ('pwd Winter77 (Office365 account)', 'Winter77'),
    ],
)
def test_more_labelled_secrets_of_other_languages(said, secret):
    assert secret not in clean(said)


@pytest.mark.parametrize(
    'said',
    [
        'पासवर्ड Office365 का बदलना है',
        'पासवर्ड Office365 में बदलें',
        'पासवर्ड: Settings में बदलें',
        'टोकन gpt-4o के लिए सीमा',
        'પાસવર્ડ Windows11 પર કામ કરતો નથી',
        'ટોકન OAuth2.0 થી મળે છે',
        'パスワードはWindows11で必要です',
        'パスワードはSHA-256でハッシュ化されます',
        'パスワードはMicrosoft365で管理します',
        'トークンはOAuth2.0で取得します',
        'パスワードをiPhone15で変更してください',
        'トークン gpt-4o の料金',
        'パスワードは2024-04-01に失効します',
        'パスワードは2024/12/31まで有効です',
        'パスワードは12:00に自動で変わります',
        'パスワードは10000回まで',
        'パスワードは1234文字まで',
        'パスワードは「Settings」から変更できます',
        'Click password "Reset now" button',
        'The password "forgotten" link is below.',
        'Passwords: rotate them every quarter',
        'Our passcode SHA-256 policy',
        'The access key F1-help2 opens the menu',
        'The access key s3Bucket is missing',
        'Password:\nUsername: marta',
        'Password:\n\nPlease ask Marta for access',
        'password =\nreturn value',
    ],
)
def test_a_name_a_date_or_a_next_line_after_a_label_stays(said):
    assert clean(said) == said


@pytest.mark.parametrize(
    'said',
    [
        'password "correct horse": ask Marta for the details',
        'पासवर्ड Winter77 : Monday report',
        'pwd Winter77 (Office365 account)',
        'パスワードはWinter77です',
        'Password (admin): Winter-77-Elk',
        'API key (test) = 9f8a7b6c5d',
    ],
)
def test_cleaning_again_takes_nothing_more(said):
    assert clean(clean(said)) == clean(said)


@pytest.mark.parametrize(
    'text',
    ['token()' * 16000, 'pwd(x)' * 16000, 'password()' * 8000, 'token(1)' * 12000 + 'あ', 'パスワード:' * 12000, 'password @' * 12000],
)
def test_labels_without_spaces_take_no_long_time(text):
    begin = time.perf_counter()
    clean(text)
    assert time.perf_counter() - begin < 2


_KEY = '9f8a7b6c5d4e3f2a1b0c'


@pytest.mark.parametrize(
    ('said', 'secret'),
    [
        (f'APIキーは{_KEY}を使ってください', _KEY),
        (f'टोकन {_KEY} का उपयोग करें', _KEY),
        (f'ટોકન {_KEY} વાપરો', _KEY),
        (f'access key {_KEY} for the bucket', _KEY),
        ('APIキーは9f8aZZ7b6c5dを使ってください', '9f8aZZ7b6c5d'),
        ('टोकन 9f8aZZ7b6c5d डालें', '9f8aZZ7b6c5d'),
        ('パスワードはWinter77に設定しました', 'Winter77'),
        ('パスワードをWinter77に変更してください', 'Winter77'),
        ('パスワードはWinter77ね', 'Winter77'),
        ('パスワードWinter77でログインして', 'Winter77'),
        ('पासवर्ड Winter77 रखा है', 'Winter77'),
        ('पासवर्ड Winter77 रखें', 'Winter77'),
        ('पासवर्ड Winter77 से लॉगिन करें', 'Winter77'),
        ('પાસવર્ડ Winter77 રાખ્યો છે', 'Winter77'),
        ('પાસવર્ડ Winter77 રાખો', 'Winter77'),
        ('पासवर्ड: Winter 77 Elk', 'Winter'),
        ('પાસવર્ડ:\nWinter77', 'Winter77'),
        ('パスワード:\nWinter@77x', 'Winter'),
        ('【パスワード】\nWinter@77x', 'Winter'),
        ('APIキー:\n9f8aZZ7b6c5d', '9f8aZZ7b6c5d'),
        ('パスワードは\nGolf@77xyz', 'Golf'),
    ],
)
def test_a_secret_before_more_words_or_on_the_next_line_is_taken_out(said, secret):
    assert secret not in clean(said)


@pytest.mark.parametrize(
    'said',
    [
        'パスワードはWindows11で必要です',
        'トークンはOAuth2.0で取得します',
        'पासवर्ड Office365 में बदलें',
        'パスワード:\nUsername: marta',
        'パスワード:\nVersion2: 新しい画面',
    ],
)
def test_a_name_with_more_words_after_it_still_stays(said):
    assert clean(said) == said


@pytest.mark.parametrize(
    'said',
    [
        'APIキーは https://platform.openai.com/v1/api-keys で発行できます',
        'टोकन https://example.com/oauth2/token से मिलता है',
        'シークレットは arn:aws:secretsmanager:us-east-1:123 にあります',
        'トークンはadmin2@example.com に送ります',
        'APIキーは user1234@example.co.jp に送りました',
        'シークレットは/etc/app2/config.yaml にあります',
        'シークレットはconfig/prod2024/settings.yamlにあります',
        'トークン claude-3-5-sonnet-20241022 の料金',
        'トークンはtext-embedding-3-small で数えます',
        'トークン usage-report-2024-12.csv を送って',
        'APIキー:\nhttps://example.com/v2/keys',
        'パスワードはWindows10よりも安全です',
        'パスワードはWindows11だけで必要です',
        'पासवर्ड Office365 रखने की जरूरत नहीं है',
        'पासवर्ड: Windows 11 पर रीसेट करें',
        'パスワード：Excel 2021 で管理',
        'पासवर्ड: Reset 2024 रिपोर्ट',
    ],
)
def test_a_link_a_path_or_a_model_after_a_label_stays(said):
    assert clean(said) == said


@pytest.mark.parametrize(
    'key',
    [
        '550e8400-e29b-41d4-a716-446655440000',
        'eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.dozjgNryP4J3jVmNHl0w5N',
        'q8Zr2mLk99Tp4Vx7Bn1c/Yd6Hs3Jf5Wg0AeUo2Ri8=',
        'sk_live_4eC39HqLyjWZpKQ2m',
        'hf_QwErTy12AsDfGh34ZxCvBn56',
        'prod_9f8a7b6c5d4e3f2a1b0c',
    ],
)
@pytest.mark.parametrize('said', ['APIキーは{}を使ってください', 'टोकन {} डालें', 'ટોકન {} નાખો', 'access key {} for the bucket'])
def test_a_key_with_marks_in_it_is_taken_out_before_more_words(said, key):
    cleaned = clean(said.format(key))
    assert key[-8:] not in cleaned
    assert '[hidden]' in cleaned


@pytest.mark.parametrize(
    'name',
    [
        'claude-sonnet-4-5-20250929',
        'gpt-4o-mini-2024-07-18',
        'Meta-Llama-3.1-70B-Instruct',
        'marketing-report-2024.pdf',
        'C:/Users/Marta/Report2024Final.pdf',
        '2024-12-31T10:00',
    ],
)
def test_a_name_with_marks_in_it_stays_before_more_words(name):
    assert clean(f'トークンは{name}を使ってください') == f'トークンは{name}を使ってください'
