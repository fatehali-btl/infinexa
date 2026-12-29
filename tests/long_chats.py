"""Long made-up chats with things that were said once, and what of them is sent when somebody asks later.

`python scripts/quiet.py python tests/long_chats.py` prints the table. It measures what reaches a model. Whether a model understands and uses it is another
question, which only a real model can answer.

The rules in ai/recall.py were made while looking at the first set. The second one has its own talk. HELD_OUT was written before the first rules were measured,
ALSO_HELD_OUT and HELD_OUT_LATER before the second ones, and nothing was changed for their numbers. When somebody tunes with them, new ones are needed.
"""

import random
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from infinexa.ai import recall
from infinexa.ai.planner import window
from infinexa.ai.providers import Turn

# What is said, how it is corrected later, and how somebody asks.
FACTS = (
    ('The monthly report goes to the folder Finance-A.', 'Put the monthly report into Finance-B instead.', 'Where does the monthly report go?'),
    ('Keep seven copies of the backup.', 'Keep twelve copies of the backup from now on.', 'How many backup copies do we keep?'),
    ('The payments service merges from develop.', 'The payments service now merges from release.', 'Which branch does payments merge from?'),
    ('Priya approves expenses above 500.', 'Tomas approves the expenses above 500 now.', 'Who approves large expenses?'),
    ('Invoices are named with the customer first.', 'Name invoices with the date first.', 'How should an invoice be named?'),
    ('The warehouse in Leeds closes at 17:30.', 'The Leeds warehouse closes at 16:00 in winter.', 'When does the warehouse in Leeds close?'),
    ('Half days count as 0.5 in the leave app.', 'Half days in the leave app count as 4 hours.', 'What does a half day count in the leave app?'),
    ('Never touch files in the Archive folder.', 'Files in Archive older than ten years may go.', 'May I delete files in Archive?'),
    ('Check the shop website every 5 minutes.', 'Check the shop website every 20 minutes only.', 'How often is the shop website checked?'),
    ('Stock below 12 pieces should be ordered.', 'Order stock when it is below 30 pieces.', 'At what level do we order stock?'),
    ('The contract with Nordlicht ends in March.', 'The Nordlicht contract was prolonged and ends in October.',
     'When does the Nordlicht contract end?'),
    ('Reports use the colour teal.', 'Use navy as the colour of reports.', 'What colour do the reports have?'),
    ('Screenshots are sorted by project name.', 'Sort screenshots by month.', 'How are screenshots sorted?'),
    ('The test server is called birch.', 'The test server was renamed to willow.', 'What is the name of the test server?'),
    ('Holiday requests need two weeks notice.', 'Holiday requests need only three days notice.', 'How much notice does a holiday request need?'),
    ('The newsletter goes out on Tuesday.', 'Send the newsletter on Friday.', 'On which day is the newsletter sent?'),
    ('Export the customer list as CSV with semicolons.', 'The customer list export should use tabs.',
     'Which separator has the export of the customer list?'),
    ('Marta looks after the printer contracts.', 'Printer contracts belong to Yusuf now.', 'Who takes care of printer contracts?'),
    ('Laptops are replaced after four years.', 'Laptops are replaced after six years.', 'When is a laptop replaced?'),
    ('Photos larger than 8 MB are made smaller.', 'Make photos smaller only above 25 MB.', 'From what size are photos made smaller?'),
    ('Sirf Rohan salary file dekh sakta hai.', 'Salary file ab sirf Meera dekh sakti hai.', 'Salary file kaun dekh sakta hai?'),
    ('Roz ka hisaab 18 baje bhejna hai.', 'Hisaab ab 20 baje bhejna hai.', 'Hisaab kitne baje bhejna hai?'),
    ('Tickets of the category hardware go to team Oak.', 'Hardware tickets go to team Pine.', 'Which team gets hardware tickets?'),
    ('The office budget is 4200 a quarter.', 'The office budget was cut to 3100.', 'How big is the office budget?'),
)  # fmt: skip
# The same questions in words that the fact itself does not use. Counting words can hardly find these.
OTHERWISE = (
    'Into which directory do I save the figures at the end of each month?', 'How many old versions stay before the first is thrown away?',
    'What is the source branch of the billing component?', 'Whose signature do I need for a big purchase?',
    'What comes first in the file title of a bill?', 'Until what time can I collect goods in Leeds?', 'How is a morning off counted?',
    'Am I allowed to clean up really old documents?', 'What is the interval of our web monitoring?', 'When do we buy new goods?',
    'Until when are we bound to Nordlicht?', 'Which shade do our printouts have?', 'What order do the screen captures have?',
    'On which machine do we try things out?', 'How early must I ask for vacation?', 'What day do subscribers get our mail?',
    'What stands between the columns of the client file?', 'Who do I call about the copier agreement?', 'How long do we use a notebook computer?',
    'Which pictures are compressed?', 'Who may open the wages?', 'When is the daily summary due?', 'Who fixes broken keyboards?',
    'How much may we spend on pens and paper?',
)  # fmt: skip
# What is said, its correction, the question in some of the same words, in other words, and something else that is true beside the first.
HELD_OUT = (
    ('Our VAT number for Austria is ATU7731.', 'Correction, the Austrian VAT number is ATU9054.', 'What is the VAT number for Austria?',
     'Which tax id belongs on papers to Vienna?', 'The VAT number for Poland is PL5512.'),
    ('Deliveries for the clinic go through gate C.', 'Deliveries for the clinic have to use gate F as of Monday.',
     'Which gate do clinic deliveries use?', 'Where does the driver enter with goods for the hospital?',
     'Visitors of the clinic park behind gate H.'),
    ('Keep the thermostat of the archive at 18 degrees.', 'The archive thermostat should be at 21 degrees.',
     'What is the archive thermostat set to?', 'How warm is it supposed to be where the old papers are?',
     'The thermostat of the canteen stays at 23 degrees.'),
    ('Olga signs the timesheets of the night shift.', 'Bruno signs the timesheets of the night shift from now on.',
     'Who signs the night shift timesheets?', 'Who confirms the hours of people working late?', 'Henrik signs the timesheets of the early shift.'),
    ('Refunds up to 80 euros need no approval.', 'Refunds up to 45 euros need no approval, everything above does.',
     'Up to what amount do refunds need no approval?', 'How much money may I give back without asking?',
     'Vouchers up to 20 euros need no signature.'),
    ('The staging database is copied every Sunday.', 'We switched to copying the staging database every Thursday.',
     'When is the staging database copied?', 'Which weekday does the duplicate for trials get made?',
     'The staging database has a readable user called viewer.'),
    ('Use Helvetica for all posters.', 'Posters use Garamond, no longer the other font.', 'Which font do posters use?',
     'What typeface is on our placards?', 'All posters are printed in A2.'),
    ('Parcels to Norway are sent with Bring.', 'Send parcels to Norway with PostNord.', 'How are parcels to Norway sent?',
     'Which carrier do we take for Oslo?', 'Parcels to Spain are sent with Correos.'),
    ('The alarm code list is with Farida.', 'The alarm code list was moved to Dmitri.', 'Who has the alarm code list?',
     'Whom do I ask when the siren has to be switched off?', 'The key list is with Anselm.'),
    ('Contracts are scanned with 300 dpi.', 'Scan contracts with 600 dpi instead.', 'With how many dpi are contracts scanned?',
     'What resolution do signed agreements need?', 'Receipts are scanned with 150 dpi.'),
    ('Leave out the column Remarks in the price table.', 'Leave out the column Discount in the price table, Remarks may stay.',
     'Which column is left out of the price table?', 'What must customers not see in the tariff overview?',
     'The price table has the currency in the last column.'),
    ('Training videos are kept for 90 days.', 'Training videos are kept for 30 days.', 'How long are training videos kept?',
     'When do the recorded lessons disappear?', 'Camera recordings are kept for 7 days.'),
    ('Dogs are allowed in the building in Ghent.', 'Dogs are no longer allowed in the building in Ghent, except guide dogs.',
     'Are dogs allowed in the Ghent building?', 'Can I bring my pet to the Belgian office?', 'Bicycles are allowed in the cellar in Ghent.'),
    ('The hotline is staffed until 22:00.', 'The hotline closes at 19:00 now.', 'Until when is the hotline staffed?',
     'How late can somebody phone us?', 'The hotline is staffed by four people.'),
    ('Number the purchase orders with the prefix PO-24.', 'Purchase orders get the prefix PO-25.', 'Which prefix do purchase orders have?',
     'How does the reference of something we buy begin?', 'Number the delivery notes with the prefix DN-24.'),
    ('Quarterly figures are rounded to thousands.', 'Round quarterly figures to hundreds.', 'How are quarterly figures rounded?',
     'How exact are the results every three months?', 'Quarterly figures are shown in euros.'),
    ('Gaadi ki chaabi Suresh ke paas hai.', 'Gaadi ki chaabi ab Kavita ke paas hai.', 'Gaadi ki chaabi kiske paas hai?', 'Car keys kaun deta hai?',
     'Godown ki chaabi Imran ke paas hai.'),
    ('दुकान सुबह 9 बजे खुलती है।', 'दुकान अब सुबह 11 बजे खुलती है।', 'दुकान सुबह कितने बजे खुलती है?', 'ग्राहक कब से आ सकते हैं?',
     'दुकान रविवार को बंद रहती है।'),
)  # fmt: skip
# To each fact of the two sets: its correction as a polite question, and something else that is true as well and holds a word of correction.
ALSO = (
    ('Can you put the monthly report into Finance-B instead?', 'The weekly report goes only to the folder Sales-C.'),
    ('Could you keep twelve copies of the backup from now on?', 'Keep only two copies of the log.'),
    ('Can you change the branch of the payments service to release?', 'The orders service now merges from staging.'),
    ('Could you let Tomas approve the expenses above 500 from now on?', 'Only Nadia approves travel above 500.'),
    ('Can you name invoices with the date first instead?', 'Offers are now named with the year first.'),
    ('Could you change the closing time of the Leeds warehouse to 16:00?', 'The warehouse in York now closes at 18:15.'),
    ('Can you count half days as 4 hours in the leave app instead?', 'Sick days count only as 1 in the leave app.'),
    ('Would you let files in Archive go after ten years instead?', 'Only touch files in the Scratch folder.'),
    ('Could you check the shop website every 20 minutes instead?', 'Check the staff website only every 60 minutes.'),
    ('Can you order stock below 30 pieces from now on?', 'Paper below 5 packs should now be ordered.'),
    ('Can you change the end of the Nordlicht contract to October?', 'The contract with Suedwind now ends in June.'),
    ('Could you use navy as the colour of reports instead?', 'Slides use only the colour amber.'),
    ('Can you sort screenshots by month instead?', 'Recordings are now sorted by speaker.'),
    ('Could you change the name of the test server to willow?', 'The mail server is now called maple.'),
    ('Can you change the notice for holiday requests to three days?', 'Requests for special leave need only one day notice.'),
    ('Could you send the newsletter on Friday instead?', 'The press letter now goes out on Monday.'),
    ('Can you use tabs in the export of the customer list instead?', 'Export the supplier list only as CSV with commas.'),
    ('Could you give the printer contracts to Yusuf from now on?', 'Only Petra looks after the phone contracts.'),
    ('Can you replace laptops after six years instead?', 'Phones are now replaced after two years.'),
    ('Could you make photos smaller only above 25 MB from now on?', 'Videos larger than 90 MB are now made smaller.'),
    ('Kya aap salary file Meera ko dikhana badal sakte hain?', 'Sirf Kabir bonus file dekh sakta hai.'),
    ('Kya aap hisaab ab se 20 baje bhej sakte hain?', 'Stock ki list ab 9 baje bhejna hai.'),
    ('Can you send hardware tickets to team Pine instead?', 'Tickets of the category software now go to team Elm.'),
    ('Could you change the office budget to 3100?', 'The travel budget is now 900 a quarter.'),
)  # fmt: skip
ALSO_HELD_OUT = (
    ('Could you change the Austrian VAT number to ATU9054?', 'The VAT number for Hungary is now HU2288.'),
    ('Can you send the deliveries for the clinic through gate F instead?', 'Deliveries for the kitchen now go through gate K.'),
    ('Would you set the archive thermostat to 21 degrees instead?', 'Keep the thermostat of the server room only at 16 degrees.'),
    ('Could you have Bruno sign the timesheets of the night shift from now on?', 'Only Irina signs the timesheets of the weekend shift.'),
    ('Can you allow refunds up to 45 euros without approval instead?', 'Discounts up to 10 euros now need no approval.'),
    ('Can you copy the staging database every Thursday instead?', 'The reporting database is now copied every Monday.'),
    ('Could you use Garamond for all posters from now on?', 'Use only Futura for all flyers.'),
    ('Could you send parcels to Norway with PostNord instead?', 'Parcels to Italy are now sent with Poste.'),
    ('Can you change the holder of the alarm code list to Dmitri?', 'The parking code list is now with Selma.'),
    ('Would you scan contracts with 600 dpi from now on?', 'Passports are scanned only with 400 dpi.'),
    ('Can you leave out the column Discount in the price table instead?', 'Leave out only the column Margin in the stock table.'),
    ('Could you keep training videos for 30 days instead?', 'Meeting recordings are now kept for 14 days.'),
    ('Can you change the rule for dogs in the Ghent building to guide dogs only?', 'Dogs are now allowed in the garden in Antwerp.'),
    ('Could you staff the hotline until 19:00 instead?', 'The reception is now staffed until 17:00.'),
    ('Can you change the prefix of purchase orders to PO-25?', 'Number the credit notes only with the prefix CN-24.'),
    ('Would you round quarterly figures to hundreds from now on?', 'Monthly figures are now rounded to tens.'),
    ('Kya aap gaadi ki chaabi ab se Kavita ko de sakte hain?', 'Office ki chaabi ab Farhan ke paas hai.'),
    ('क्या आप दुकान सुबह 11 बजे खोल सकते हैं?', 'गोदाम अब सुबह 7 बजे खुलता है।'),
)  # fmt: skip
# Written after the review of the first rules and before the numbers of the second ones: what is said, its correction, the same as a polite question,
# how somebody asks, in other words, and twice something else that is true as well.
HELD_OUT_LATER = (
    ('Minutes of the board are written by Celine.', 'Minutes of the board are written by Tariq instead.',
     'Could you have Tariq write the minutes of the board from now on?', 'Who writes the minutes of the board?',
     'Who takes notes when the directors sit together?', 'Minutes of the works council are written by Joost.',
     'Minutes of the safety round are now written by Aino.'),
    ('Never call customers in Japan before 9:00.', 'You may call customers in Japan from 8:00 on.',
     'Can you move the first call to customers in Japan to 8:00?', 'When may we call customers in Japan?', 'How early may the phone ring in Tokyo?',
     'Never call customers in Brazil before 13:00.', 'Only call customers in Canada after 15:00.'),
    ('Samples from the lab in Basel go to Doctor Reyes.', 'Samples from the lab in Basel go to Doctor Lindqvist now.',
     'Could you send samples from the lab in Basel to Doctor Lindqvist instead?', 'Who gets the samples from the lab in Basel?',
     'Whom do the Swiss test tubes reach?', 'Samples from the lab in Turin go to Doctor Moretti.',
     'Samples from the lab in Porto now go only to Doctor Costa.'),
    ('Badges for guests are yellow.', 'Badges for guests are green instead.', 'Can you change the badges for guests to green?',
     'Which colour are badges for guests?', 'How do I recognise a visitor?', 'Badges for drivers are grey.', 'Badges for trainees are now orange.'),
    ('Payroll is locked on the 24th.', 'Payroll is locked on the 21st from now on.', 'Would you lock payroll on the 21st instead?',
     'When is payroll locked?', "What is the last day to alter somebody's salary?", 'Payroll is checked by two people.',
     'The time sheet is now locked on the 19th.'),
    ('Do not print labels on the machine in hall 2.', 'Labels may be printed on the machine in hall 2 again.',
     'Could you print labels on the machine in hall 2 again from now on?', 'May labels be printed in hall 2?',
     'Which device is off limits for stickers?', 'Do not print letters on the machine in hall 5.', 'Only print labels on the machine in hall 7.'),
    ('Complaints about noise are answered within two days.', 'Complaints about noise are answered within five days.',
     'Can you answer complaints about noise within five days instead?', 'How fast are complaints about noise answered?',
     'How long may a reply to an angry neighbour take?', 'Complaints about smell are answered within eight days.',
     'Complaints about parking must now be answered within three days.'),
    ('Order coffee from Bellini.', 'Order coffee from Nordrost instead.', 'Could you order coffee from Nordrost from now on?',
     'Where do we order coffee?', 'Who delivers the beans?', 'Order tea from Harrow.', 'Order milk only from Alpenhof.'),
    ('The lift in the east wing is serviced in April.', 'The lift in the east wing is serviced in September from now on.',
     'Can you move the service of the lift in the east wing to September?', 'When is the lift in the east wing serviced?',
     'In which month does the elevator mechanic visit us?', 'The lift in the west wing is serviced in May.',
     'The lift in the north wing is now serviced in January.'),
    ('Quotes for schools get 15 percent off.', 'Quotes for schools get only 8 percent off.',
     'Could you change the discount in quotes for schools to 8 percent?', 'How much percent off do quotes for schools get?',
     'What price cut do teachers receive?', 'Quotes for clubs get 5 percent off.', 'Quotes for hospitals now get 12 percent off.'),
)  # fmt: skip
THINGS = (
    'report', 'backup', 'payments service', 'expenses', 'invoice', 'warehouse', 'leave app', 'Archive folder', 'shop website', 'stock', 'contract',
    'colour', 'screenshots', 'test server', 'holiday request', 'newsletter', 'customer list', 'printer', 'laptop', 'photos', 'salary file', 'hisaab',
    'hardware ticket', 'office budget',
)  # fmt: skip
NEAR = (
    'I just looked at the {} again and it seems fine.', 'My colleague has a question about the {}.', 'Can the {} be shown next to the {}?',
    'The {} came up in the meeting today.', 'Is the {} on the first page?', 'Somebody printed the {} yesterday.',
    'I could not open the {} this morning, now it works.',
)  # fmt: skip
TALK = (
    'Thanks, that looks good.', 'Can you make the title a bit shorter?', 'Show me the draft again please.', 'What else could I add here?',
    'Okay, go on.', 'I will look at it tomorrow with my colleague.', 'Why is this step before the other one?', 'That was a typo, sorry.',
    'Which steps are there now?', 'Explain the second step in simple words.', 'Can the table have another column?', 'Move the button to the top.',
    'The list is too long for my screen.', 'How long will this take when it runs?', 'I like the first version better.',
    'Is there a way to try it without changing anything?', 'My colleague asked whether the report can be printed.',
    'The folder has many files, is that a problem?', 'Does the server need to be on for this?',
)  # fmt: skip


# The talk of the held-out chats is put together from more parts, because talk that repeats itself makes what matters easy to see.
WHO = (
    'Lena', 'my boss', 'the intern', 'Pavel', 'a customer', 'the auditor', 'Ines', 'the cleaner', 'our lawyer', 'Mr Okafor', 'the neighbour',
    'somebody from IT', 'my sister', 'the courier',
)  # fmt: skip
DID = (
    'called about', 'laughed at', 'complained about', 'was curious about', 'lost', 'found', 'photographed', 'forgot', 'translated', 'asked for',
    'praised', 'misread', 'paid for', 'sent me', 'described', 'ignored',
)  # fmt: skip
WHAT = (
    'the clinic', 'a parcel from Norway', 'the posters', 'an old contract', 'the hotline', 'the price table', 'two dogs', 'the timesheets',
    'a refund', 'the archive', 'a training video', 'the alarm', 'a purchase order', 'the staging database', 'the quarterly figures', 'a broken lamp',
    'the coffee machine', 'the elevator', 'a birthday cake', 'an umbrella', 'the parking space', 'the visitor book', 'a strange invoice',
    'the meeting room', 'the new chairs', 'a flat tyre', 'the window blinds', 'the staff photo', 'a wrong address', 'the summer party',
)  # fmt: skip
WHEN = (
    'this morning', 'yesterday at 14:20', 'on Tuesday', 'during lunch', 'in the train', 'before the call', 'last week', 'around 11',
    'after 3 attempts', 'in October', 'twice', 'at the airport', 'while it rained',
)  # fmt: skip
AND = (
    'That was funny.', 'I will tell you more later.', 'Not important for us.', 'What do you think?', 'It took 40 minutes.', 'Never mind.',
    'I only mention it.', 'Can you follow?', 'Let us go on with the page.', 'It is fixed now.', 'Everybody was a bit confused.',
    'Make the heading blue.', 'Put the button on the left.', 'Is the chart ready?', 'Show the preview.', '',
)  # fmt: skip

Window = Callable[[list[Turn]], tuple[list[Turn], int]]


@dataclass(frozen=True)
class Fact:
    said: str
    # In two ways of saying it.
    corrected: tuple[str, str]
    # In some of the same words, and in others.
    asked: tuple[str, str]
    # Something else that is true as well and sounds alike.
    beside: tuple[str, ...]


KNOWN = [
    Fact(said, (corrected, polite), (ask, other), (beside,)) for (said, corrected, ask), other, (polite, beside) in zip(FACTS, OTHERWISE, ALSO, strict=True)
]
UNSEEN = [
    Fact(said, (corrected, polite), (ask, other), (beside, second))
    for (said, corrected, ask, other, beside), (polite, second) in zip(HELD_OUT, ALSO_HELD_OUT, strict=True)
] + [Fact(said, (corrected, polite), (ask, other), (one, two)) for said, corrected, polite, ask, other, one, two in HELD_OUT_LATER]


@dataclass
class Measured:
    messages: int
    asked: int = 0
    # What counts now was sent.
    found: int = 0
    # First messages that were corrected later and sent, and how many of them without a mark.
    corrected: int = 0
    outdated: int = 0
    # First messages that still hold and were sent, and how many of them were marked as replaced or as perhaps replaced.
    valid: int = 0
    denied: int = 0
    doubted: int = 0
    letters: int = 0
    milliseconds: float = 0
    slowest: float = 0

    @property
    def tokens(self) -> int:
        """Estimated with four letters for each. Only the model itself can count them."""
        return self.letters // 4


def _known_talk(rng: random.Random) -> str:
    return f'{rng.choice(TALK)} {rng.choice(NEAR).format(rng.choice(THINGS), rng.choice(THINGS))}'


def _unseen_talk(rng: random.Random) -> str:
    who = rng.choice(WHO)
    return f'{who[0].upper()}{who[1:]} {rng.choice(DID)} {rng.choice(WHAT)} {rng.choice(WHEN)}. {rng.choice(AND)}'.strip()


def chat(messages: int, seed: int, unseen: bool = False) -> tuple[list[Turn], list[tuple[Fact, str]]]:
    """A chat with every fact said once and a third of them corrected later. With each fact its correction, or nothing."""
    rng = random.Random(seed)
    people = messages // 2
    talk = _unseen_talk if unseen else _known_talk
    texts = [talk(rng) for _ in range(people)]
    texts[0] = 'I want to put the work of our small office in order, one thing after the other.'
    # As many things as such a chat would hold, and none in the part that is always sent.
    all_facts = UNSEEN if unseen else KNOWN
    facts = rng.sample(all_facts, min(len(all_facts), (people - 11) // 3))
    count = len(facts) // 3
    places = rng.sample(range(1, people - 11), 2 * len(facts))
    said = []
    for n, fact in enumerate(facts):
        at, then = sorted(places[2 * n : 2 * n + 2])
        second = rng.choice(fact.corrected if n < count else fact.beside)
        texts[at] = f'{fact.said} {rng.choice(TALK)}'
        texts[then] = f'{rng.choice(TALK)} {second}'
        said.append((fact, second if n < count else ''))
    turns = [t for text in texts for t in (Turn('user', text), Turn('assistant', 'I changed the draft. Look at it on the right.'))]
    return turns, said


def measure(messages: int, chats: int = 5, otherwise: bool = False, unseen: bool = False, of: Window = window) -> Measured:
    m = Measured(messages)
    spent = []
    for seed in range(chats):
        turns, facts = chat(messages, seed, unseen)
        for fact, corrected in facts:
            begun = time.perf_counter()
            sent, _ = of([*turns, Turn('user', fact.asked[otherwise])])
            spent.append(1000 * (time.perf_counter() - begun))
            lines = '\n'.join(t.text for t in sent[:-1]).splitlines()
            first = [line for line in lines if fact.said in line]
            m.asked += 1
            m.found += any((corrected or fact.said) in line for line in lines)
            m.corrected += bool(corrected) and bool(first)
            m.valid += not corrected and bool(first)
            m.outdated += bool(corrected) and any(not line.endswith((recall.REPLACED, recall.PERHAPS)) for line in first)
            m.denied += not corrected and any(line.endswith(recall.REPLACED) for line in first)
            m.doubted += not corrected and any(line.endswith(recall.PERHAPS) for line in first)
            m.letters += sum(len(t.text) for t in sent)
    m.letters //= m.asked
    m.milliseconds, m.slowest = round(sum(spent) / len(spent), 1), round(max(spent), 1)
    return m


def table(unseen: bool, of: Window = window) -> None:
    print(
        '| Messages | Question words | Reached the model | Outdated, no mark | Valid, replaced | Valid, perhaps | Letters | About tokens | ms: mean, slowest |'
    )
    print('|---|---|---|---|---|---|---|---|---|')
    for size in (100, 200, 500, 1000):
        for otherwise in (False, True):
            m = measure(size, otherwise=otherwise, unseen=unseen, of=of)
            print(
                f'| {size} | {"others" if otherwise else "same"} | {m.found} of {m.asked} | {m.outdated} of {m.corrected} | {m.denied} of {m.valid} | '
                f'{m.doubted} of {m.valid} | {m.letters} | {m.tokens} | {m.milliseconds}, {m.slowest} |'
            )


if __name__ == '__main__':
    print('The set that the rules were made with\n')
    table(unseen=False)
    if '--known' not in sys.argv:
        print('\nThe held-out set\n')
        table(unseen=True)
