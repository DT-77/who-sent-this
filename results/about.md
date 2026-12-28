# What it gets right and wrong

## Copied suppliers, money, QR codes and files

These checks were added in the evening of 27 December 2026. Police reports describe how companies lose money to emails: a supplier's address with one wrong letter, a new bank account, and a boss who needs gift cards. The version before noticed little of that.

"Before" is the version of that afternoon. All emails were tested without internet. **Each try used honest emails from mailing lists that were new to the rules:**

| Honest emails | Emails | Looks fake | Be careful, before | Be careful, now | What went wrong |
|---|---|---|---|---|---|
| First try | 1,500 | 0 | 21 (1.4%) | 30 (2.0%) | Links to mail-archive.com were called a copy of archive.today |
| Second try, 24 other lists | 1,500 | 0 | 130 (8.7%) | 130 (8.7%) | "GitHub Bot" in the name of a project's own program was called a copy of GitHub |
| Third try, 34 other lists | 1,500 | 0 | 77 (5.1%) | **1 (0.1%)** | |

Each mistake was fixed before the next try. With both fixes, the first set gets 21 warnings and the second 3. The other set of honest list emails, which was used to build the rules, gets 18 in 1,000.

**Phishing emails that were not used to build these checks.** Some of them had been used earlier, for the older rules about the hidden lines, so both versions may look a little too good here:

| | Emails | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|---|
| From 2026, before | 1,500 | 152 (10%) | 1,289 (86%) | 0 | 59 (4%) |
| From 2026, now | 1,500 | 679 (45%) | 762 (51%) | 0 | 59 (4%) |
| From 2026 without Microsoft's mark, before | 1,500 | 152 (10%) | 1,126 (75%) | 16 (1%) | 206 (14%) |
| From 2026 without Microsoft's mark, now | 1,500 | 679 (45%) | 602 (40%) | 16 (1%) | 203 (14%) |
| Older, before | 1,500 | 184 (12%) | 1,186 (79%) | 7 | 123 (8%) |
| Older, now | 1,500 | 378 (25%) | 1,004 (67%) | 6 | 112 (7%) |

- **What changed:** many scams went from "Be careful" to "Looks fake", because small signs from the sender and from the text now count together. Hardly any more scams are noticed than before.
- **One habit does much of the work.** Of the 679, 482 begin with random letters, a trick against spam filters.
- **Private mailboxes from PhishPLENS:** of 56 honest emails, 0 are called fake and 2 get a warning, as before. Of 43 phishing emails, 12 instead of 3 are called fake. These emails had been used to build the rules.
- **After this test,** 1,225 names were added to the company list and 556 were taken out, mostly towns. The same emails were run once more: nothing changed for the honest ones, and two more scams got a warning.

**The parts, one by one:**

- **New bank account:** there is no public collection of real emails from fake suppliers, so nobody can say how many it finds. The [Enron emails](https://www.cs.cmu.edu/~enron/) show the wrong warnings: in 49,994 real office emails that were never used to build the rule, it was found 9 times. Seven were about a changed account. Two spoke of "a chunk of change in my bank account", which is fixed. A request for gift cards was never found.
- **A real supplier who changes the bank gets a warning too.** A thief in the supplier's own mailbox writes the same sentence, so only a call can tell them apart.
- **QR codes:** 700 made-up codes of every size, with logos, in colour, turned and resized, were all read, the same as by the program [ZXing](https://github.com/zxing-cpp/zxing-cpp). In 14,180 real scams, only three pictures with a readable code were found, so this is hardly tested on real ones.
- **PDFs:** in 118 PDFs from real scams, it found 813 links. It missed 12 servers that the program [pypdf](https://github.com/py-pdf/pypdf) found, nearly all in one file with hundreds of links, because it stops after 300.
- **Outlook files:** 68 `.msg` files from the test folders of open-source mail programs gave the same 13,196 pieces as the program [olefile](https://github.com/decalage2/olefile). 3,779 damaged copies didn't crash it, and the slowest took 1.8 seconds.
- **Look-alikes of 11,500 companies:** among the 300,000 most visited websites, 82 were called a look-alike. Some of them are bad, and most are not. With a list of 18,000 companies it was 122, bing.com was one of them, and only two more scams in 1,200 were found. So the shorter list stayed.

## Links, text, company names and `--online`

These checks were added last, on 27 December 2026. They were built on 2,192 phishing emails from 2026, 2,000 emails from mailing lists, and the private emails below.

**The first fair test failed.** On 1,000 new emails from mailing lists, 63 (6.3%) got a warning, instead of 1. Nearly all had a link to `github.io`, which the rule called "a place where anyone can open a page". Programmers link there all the time, and only 1 of about 3,500 scams did. So such places don't count any more.

**The second test** used emails that were still unseen, and nothing was changed after it:

| Without internet | Emails | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|---|
| Mailing lists, before | 1,000 | 0 | 4 | 996 | 0 |
| Mailing lists, now | 1,000 | 0 | 6 | 994 | 0 |
| Phishing, before | 1,436 | 48 | 1,317 | 0 | 71 (5%) |
| Phishing, now | 1,436 | 138 | 1,246 | 0 | 52 (4%) |
| Phishing without Microsoft's mark, before | 1,436 | 48 | 905 | 51 | 432 (30%) |
| Phishing without Microsoft's mark, now | 1,436 | 138 | 1,066 | 27 | 205 (14%) |

The newest months changed most. These are scams that pass as "address is real", without Microsoft's mark:

| | Before | Now |
|---|---|---|
| December 2026 | 126 of 157 (80%) | 11 (7%) |
| November 2026 | 119 of 154 (77%) | 35 (23%) |
| October 2026 | 26 of 205 (13%) | 15 (7%) |
| July 2026 | 17 of 170 (10%) | 17 (10%) |

**With `--online`,** on a part of the same emails:

| | Emails | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|---|
| Mailing lists, offline | 300 | 0 | 2 | 298 | 0 |
| Mailing lists, online | 300 | 0 | 4 | 109 | 187 |
| Phishing October to December without Microsoft's mark, offline | 516 | 70 | 384 | 1 | 61 (12%) |
| Phishing October to December without Microsoft's mark, online | 516 | 78 | 387 | 0 | 51 (10%) |

- **The signature check** gave the same result as [dkimpy](https://pypi.org/project/dkimpy/), a common program for this, on 744 signatures from real emails, of which 301 were good. Dates were left out of this comparison. It also passes the signed example in RFC 8463.
- **New names:** of 200 scams from November 2026, 144 (72%) had a sender or a link with a name younger than half a year. None of 132 honest emails had one. It works less well on old emails, because many scam names are gone by then.
- **Microsoft accounts:** nine honest companies whose account has another name, or a similar one, were checked. Microsoft called each pair one customer. Of three scams, two accounts belonged to somebody else, and one was gone.
- **Scams come in waves.** Many of these emails are copies from the same senders, in the new set too. A new wave with other tricks will do better.
- **An earlier email:** 105 pairs from 35 honest people were compared. One pair (1%) looked like a stolen account. There is no public collection of stolen accounts, so nobody knows how many it finds.

## Real emails in Gmail

69 emails that people had saved from Gmail lie in the test folders of open-source mail programs. The tool found the right lines in all of them: 48 were "The address is real", 13 "Can't tell", 6 "Be careful" and 2 "Looks fake". The 13 are mostly from 2015 or earlier, when such lines were rare. One of the two fakes really fails the check, and the other shows a second address in its name. Both are test emails of programmers, so they are not in the count of false alarms.

## Real private emails and newsletters

[PhishPLENS](https://zenodo.org/records/23579138) is an open collection from a Polish university, with emails from 2022 to 2026. Part of it comes from private mailboxes of students: newsletters, shops, online services and scams. This was the first try, with the mail service named by `--trust`, because the collectors removed the route:

| | Emails | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|---|
| Private mailboxes, honest | 56 | 0 | 5 | 5 | 46 |
| Private mailboxes, phishing | 43 | 3 | 16 | 8 | 16 |
| Private mailboxes, advertising nobody asked for | 50 | 0 | 5 | 11 | 34 |
| University, honest | 79 | 1 | 9 | 68 | 1 |
| University, phishing | 334 | 37 | 121 | 169 | 7 |
| University, advertising nobody asked for | 82 | 0 | 11 | 70 | 1 |
| Written by the researchers, honest | 111 | 0 | 0 | 111 | 0 |

- **Fixed after that:** iCloud may write from apple.com, and Facebook from facebookmail.com. An invoice service that shows its customer as the sender is no longer called fake. A sender whose whole name is "Booking" now gets a warning, and so do invisible letters in the subject.
- **After the fixes,** 2 instead of 5 of the 56 private honest emails get a warning. That isn't a fair test any more, because the rules have seen them.
- **Most university emails** have no check results left, so "Can't tell" is the right answer. Names in this collection were replaced by the researchers, which changes some answers.

## Honest companies with a Microsoft account

One rule gives a warning if the only signature comes from a Microsoft account with a name that doesn't fit. In 30,880 emails on Apache's lists, 32 honest companies had signed with such an account. The name fits at 23 of them. Four more have their own signature too, so nothing happens. **Five (16%) would get a wrong "Be careful".** Their accounts have an old or a short name. The rule stays, as a mild sign, because it caught 33 of 2,065 phishing emails that passed every check.

## Real emails, month by month

On 27 December 2026 the tool was tested on 21,294 more real emails, starting with December 2026 and going back to July 2025. Only the headers were kept, outside this project.

Each month was first tested with the rules as they were, and only then used to find mistakes. So every line below is a first try, on emails that the rules had never seen.

| Month | Honest emails | Called fake | Got a warning | Phishing emails | Passed as "address is real" | Other spam | Fake or warning |
|---|---|---|---|---|---|---|---|
| December 2026 | 638 | 0 | 191 | 191 | 175 (92%) | 250 | 36 |
| November 2026 | 850 | 0 | 208 | 191 | 43 (23%) | 228 | 54 |
| October 2026 | 716 | 0 | 7 | 192 | 11 (6%) | 156 | 35 |
| September 2026 | 850 | 0 | 11 | 8 | 0 (0%) | 250 | 41 |
| August 2026 | 850 | 0 | 12 | 30 | 0 (0%) | 250 | 29 |
| July 2026 | 732 | 0 | 13 | 195 | 5 (3%) | 250 | 32 |
| June 2026 | 850 | 0 | 12 | 196 | 5 (3%) | 250 | 33 |
| May 2026 | 850 | 0 | 13 | 198 | 2 (1%) | 250 | 74 |
| April 2026 | 850 | 0 | 17 | 106 | 12 (11%) | 250 | 78 |
| March 2026 | 850 | 0 | 16 | 114 | 0 (0%) | 250 | 53 |
| February 2026 | 850 | 0 | 41 | 200 | 1 (0%) | 250 | 57 |
| January 2026 | 850 | 0 | 14 | 79 | 9 (11%) | 250 | 66 |
| December 2025 | 850 | 0 | 32 | 97 | 7 (7%) | 250 | 87 |
| November 2025 | 850 | 1 | 25 | 165 | 26 (16%) | 250 | 98 |
| October 2025 | 850 | 0 | 28 | 54 | 11 (20%) | 250 | 78 |
| September 2025 | 850 | 0 | 13 | 49 | 5 (10%) | 250 | 59 |
| August 2025 | 850 | 0 | 35 | 0 | | 250 | 91 |
| July 2025 | 850 | 0 | 21 | 9 | 1 (11%) | 250 | 95 |

September and October 2025 were tested after the big changes, with nothing changed in between:

| | Emails | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|---|
| Honest | 1,700 | 0 | 41 | 1,539 | 120 |
| Phishing Pot | 103 | 4 | 83 | 0 | 16 |
| Bruce Guenter's spam archive | 500 | 16 | 121 | 363 | 0 |

**How much comes from the spam filter:** most phishing emails here carry a line in which Microsoft calls them spam, and the tool reads it since this test. This is what the finished rules do without that line:

| Phishing that passes as "address is real" | With the line | Without it |
|---|---|---|
| December 2026 | 15 of 191 (8%) | 168 of 191 (88%) |
| November 2026 | 42 of 191 (22%) | 152 of 191 (80%) |
| October 2026 | 11 of 192 (6%) | 30 of 192 (16%) |
| September and October 2025 | 16 of 103 (16%) | 46 of 103 (45%) |

So the newest scams have perfect headers. They come from real addresses that somebody bought for a few days, and headers alone can't show that.

**What these months taught:**

- **Somebody else's Microsoft account.** In April 2026, scammers sent as a car maker and as a newspaper, and every check passed. Those companies allow all of Microsoft's shared servers, and any Microsoft customer can send from there. The signature showed a stranger's account. The tool now looks at that.
- **Letters from another alphabet in the name,** and sender addresses that can't exist.
- **Too many warnings** on messages "via GitHub", on emails that lists had changed, and on colleagues who send from outside. The last one was a new rule of this test. It warned about hundreds of honest emails and very few fakes, so it's only a note now.

**How to read these numbers:**

- The honest emails come from Apache and GNU mailing lists: people, and automatic messages. For these, the tool was told to trust apache.org or gnu.org.
- GNU's lists and the spam archive have no check results, so "Can't tell" is the right answer for most of them.
- Phishing Pot is made of emails that were collected as phishing or spam, so nearly all of them carry the spam line. In a normal inbox, fewer scams will have it.
- Phishing Pot had few emails for August and September. Its emails with a removed sender (47) were left out.
- July and August 2025 showed one more bug: addresses from eight countries, such as South Africa and Nepal, were said to be impossible. That is fixed.

## Real emails, the first test

Earlier on the same day, an older version was run on 7,504 emails from other public collections. Only the headers were kept, outside this project. Each collection was split in half by a fixed rule. One half was used to find mistakes. The other half was only used for the numbers here. The finished rules were run on it again later: the honest emails stayed about the same, and 219 instead of 300 of Nazario's phishing emails pass as "address is real".

| The unseen half | Emails | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|---|
| Honest: 12 Apache mailing lists, October and November 2026 | 565 | 0 | 47 | 253 | 265 |
| Honest: SpamAssassin corpus, 2002 and 2003 | 1,895 | 0 | 7 | 1,888 | 0 |
| Honest: the same, emails that are easy to mistake for spam | 125 | 1 | 27 | 97 | 0 |
| Phishing: Jose Nazario's corpus, 2022 to 2025 | 748 | 204 | 218 | 26 | 300 |
| Phishing and spam: a random part of Phishing Pot | 422 | 20 | 210 | 55 | 137 |

The version from before the fixes, on the same half:

| The unseen half | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|
| Honest: Apache mailing lists | 1 | 340 | 212 | 12 |
| Honest: SpamAssassin corpus | 0 | 388 | 1,507 | 0 |
| Honest: easy to mistake for spam | 1 | 30 | 94 | 0 |
| Phishing: Jose Nazario's corpus | 40 | 424 | 25 | 259 |
| Phishing and spam: Phishing Pot | 18 | 189 | 55 | 160 |

**What the real emails taught:**

- Most scams pass the checks, because the sender owns the address. The answer used to be "No sign of a fake sender", which sounded too safe. It is now "The address is real. The email can still be a scam".
- Some mail services write their results under all other lines, not on top.
- Scammers put the name of your own company into the sender name. That is now a strong sign.
- Mailing lists got a warning far too often, because answers go to the list.

**How to read these numbers:**

- The old emails have no check results, so "Can't tell" is the right answer for most of them.
- For the Apache lists, the tool was told to trust apache.org, because the archive is a second service behind it.
- 38 emails of Phishing Pot were left out, because the collectors had removed the sender's address.
- Nazario's emails all went to one mailbox, and waves of the same scam are in both halves. Other mailboxes will give other numbers.
- Newsletters, shops and private emails of today were not in here. They were tested later, see above.

## Made-up emails, first try

Before the real emails, 30 made-up ones were written after the rules had been frozen. This was their first run:

| | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|
| 16 honest emails | 2 | 5 | 1 | 8 |
| 14 fake emails | 6 | 7 | 0 | 1 |

Three mistakes were fixed after that. An email from one Microsoft 365 company to another got a warning, a wrong clock got one too, and the word "Office" in a name counted as a brand.

## Look-alikes, checked on real website names

The look-alike rule was run on the [Tranco list](https://tranco-list.eu/) of the most visited websites.

- **First try, top 10,000 names:** 36 strong and 21 weak signs. Most were honest country versions such as google.com.hk, so the rule was fixed.
- **Then 50,000 names that it had not seen:** no strong sign and 48 weak ones. Most of them are honest, such as google.net.
