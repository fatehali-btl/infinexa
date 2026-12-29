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
