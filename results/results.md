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

## All samples, with the finished rules

| | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|
| 37 honest emails | 3 | 8 | 2 | 24 |
| 37 fake emails | 21 | 10 | 2 | 4 |

### Honest emails

| Sample | What it is | Answer |
|---|---|---|
| honest-01-bank | A bank statement, everything passes | Address is real |
| honest-02-microsoft | An order, received by Microsoft 365 | Address is real |
| honest-03-small-server | A small company with SPF only and no DMARC | Address is real |
| honest-04-newsletter | A newsletter sent through another company, set up well | Address is real |
| honest-05-forwarded | Forwarded by an old school address. SPF breaks, the signature stays | Address is real |
| honest-06-list-new-style | A mailing list that writes its own address into the sender line | Address is real |
| honest-07-list-old-style | A mailing list that keeps the first sender and changes the text | Be careful |
| honest-08-list-strict-sender | The same list, but the sender's company asks to refuse failures | Be careful |
| honest-09-contact-form | A contact form. The answer should go to the visitor | Be careful |
| honest-10-invoice-service | A small company that uses an invoice service without setting it up | Be careful |
| honest-11-friend | A friend with a free mailbox | Address is real |
| honest-12-colleague | A colleague, sent inside the company without any check | Can't tell |
| honest-13-filter-in-front | A company filter stands in front of Microsoft 365 and breaks the checks | Looks fake |
| honest-14-slow | A server that makes unknown senders wait. It took 9 hours | Address is real |
| honest-15-gmail-to-gmail | From one Google mailbox to another | Address is real |
| honest-16-help-desk | A shop whose answers go to its help desk service | Address is real |
| honest-17-calendar* | A booking service that writes for somebody else | Address is real |
| honest-18-forward-with-footer* | A school that forwards, adds a footer and rewrites the return path | Be careful |
| honest-19-forward-virus-scan* | A small company forwards your bank's email, and its virus scanner adds a line to it | Looks fake |
| honest-20-umlaut* | A bakery with an umlaut in its name | Address is real |
| honest-21-similar-company* | Another honest company whose name is one letter away from the bank's | Be careful |
| honest-22-group* | A group in Google Workspace | Address is real |
| honest-23-microsoft-to-microsoft* | Both sides use Microsoft 365 | Address is real |
| honest-24-server-job* | A nightly job on the company's own web server | Can't tell |
| honest-25-marketplace* | A marketplace that hides the buyer's address | Address is real |
| honest-26-payroll* | A payroll service that writes in your company's name, not set up fully | Looks fake |
| honest-27-lookup-trouble* | A shop, on a day when one lookup didn't work | Address is real |
| honest-28-emoji* | A name in Japanese, with an emoji made of several parts | Address is real |
| honest-29-exim* | A server that runs Exim | Address is real |
| honest-30-wrong-clock* | A friend whose laptop is three days ahead | Address is real |
| honest-31-address-as-name* | The name is the same as the address | Address is real |
| honest-32-charity-tool* | A charity that uses a free mailbox for answers | Be careful |
| honest-33-newsletter-clicks* | A shop newsletter that counts clicks through another company | Address is real |
| honest-34-sent-on* | A colleague who sends a strange email on as an attachment | Address is real |
| honest-35-same-bank* | A supplier who says that the bank account stays the same | Address is real |
| honest-36-ticket* | A ticket with a QR code of the theatre | Address is real |
| honest-37-new-bank* | A supplier who really has a new bank account | Be careful |

### Fake emails

| Sample | What it is | Answer |
|---|---|---|
| fake-01-bank | The bank's address, sent from a stranger's server | Looks fake |
| fake-02-bank-written-pass | The same, but the sender wrote "all checks passed" into the email | Looks fake |
| fake-03-made-up-route | The mail service wrote no results. The sender made up a pass, and a route to go with it | Be careful |
| fake-04-look-alike | A look-alike name with a zero. It passes every check, because the scammer owns it | Looks fake |
| fake-05-other-alphabet | A look-alike name with a Cyrillic letter | Looks fake |
| fake-06-reply-trap | A supplier's address, but the answer goes to a look-alike | Looks fake |
| fake-07-long-name | The bank's name stands in front of another name | Looks fake |
| fake-08-two-senders | Two sender lines, one for the check and one for your eyes | Looks fake |
| fake-09-own-company | The boss's real address, but sent from outside | Looks fake |
| fake-10-address-in-name | The boss's address stands in the name, and a free mailbox behind it | Looks fake |
| fake-11-boss-free-mailbox | Only the boss's name, with a free mailbox. Nothing in the lines gives it away | Address is real |
| fake-12-stolen-account | A scam from a supplier's real account that was stolen | Address is real |
| fake-13-fake-list | A forged bank email dressed up as a mailing list | Be careful |
| fake-14-no-protection | A company that doesn't protect its name. Anyone can write it | Can't tell |
| fake-15-one-letter | One letter is missing in the name | Be careful |
| fake-16-free-mailbox-answer | A forged supplier, and the answer goes to a free mailbox | Looks fake |
| fake-17-letters-in-name* | The bank's name with a letter from another alphabet, from an unrelated address | Looks fake |
| fake-18-from-yourself* | "I hacked you", sent from your own address | Looks fake |
| fake-19-lottery* | A free mailbox, and the answer goes to another one | Be careful |
| fake-20-glued-word* | The bank's name with "secure" glued to it. All checks pass | Be careful |
| fake-21-website-in-name* | The bank's website as the name | Be careful |
| fake-22-dashes* | The bank's website written with a dash, in front of another name | Looks fake |
| fake-23-mail-service-abuse* | Sent through a normal newsletter service, in the name of a shop that doesn't protect itself | Be careful |
| fake-24-backwards* | A name with a code that turns text around | Be careful |
| fake-25-server-name* | A stranger's server that uses your company's server name | Can't tell |
| fake-26-two-addresses* | One sender line with the bank's address and the scammer's | Looks fake |
| fake-27-prize* | A scam from its own address, set up correctly | Address is real |
| fake-28-shared-file* | A made-up file sharing service, set up correctly | Address is real |
| fake-29-direct-send* | Your own company's address, handed to Microsoft 365 by a stranger | Looks fake |
| fake-30-quarantine* | A shop's address, and its owner wants such emails in the spam folder | Looks fake |
| fake-31-hidden-link* | A login link that starts with the bank's name, but opens another place | Looks fake |
| fake-32-program* | An invoice that is really a program | Looks fake |
| fake-33-random-letters* | A prize from its own address, with random letters against filters | Be careful |
| fake-34-supplier* | A copied supplier with a new bank account. One letter i is an l | Looks fake |
| fake-35-boss-gift-cards* | "Your boss" from a strange address, who needs gift cards | Looks fake |
| fake-36-code-to-scan* | A login page in a QR code, with the bank's name in front | Looks fake |
| fake-37-taken-over-supplier* | A real supplier's mailbox that a thief took over, with a new bank account | Be careful |

### Broken emails

| Sample | What it is | Answer |
|---|---|---|
| broken-01-web-code | Web page code in the name, subject and route | Can't tell |
| broken-02-screen-codes | Codes that would colour or clear a terminal, and text that runs backwards | Be careful |
| broken-03-bad-codes | Wrong encodings, dates that don't exist and brackets that never close | Be careful |
| broken-04-no-sender | An alarm system that sends no sender line | Be careful |

\* from the second set.
