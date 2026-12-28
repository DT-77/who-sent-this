# Who sent this?

It reads an email and explains in plain words whether the sender looks fake. Try it in your browser, or run it with only Python: it never opens a link or a file, and works offline unless you ask for more.

![The report for a made-up email. It says that the sender looks fake, why, and which lines can be believed.](docs/report-bank.png)

## Try it in your browser

**[dt-77.github.io/who-sent-this](https://dt-77.github.io/who-sent-this/)** has nothing to install:

- **Check an email:** paste it or open a file. The check runs on your device, and the page isn't allowed to send anything anywhere.
- **Fake or real?** A small game with ten made-up emails. Can you find the fake ones?

![The page with a made-up email. A blue edge marks the lines that can be believed, a striped edge the ones that the sender could have made up.](docs/page.png)

## Or run the program

It can do more than the page, such as checking a signature online. It needs Python 3.10 or newer, and nothing to install. This opens the report in the picture:

```
python who_sent_this.py samples/fake-02-bank-written-pass.eml --open
```

For your own email, save it as an `.eml` or `.msg` file, or start it without a file and paste the lines:

- **Gmail:** open the email, three dots, "Show original".
- **Outlook on the web:** three dots, "View", "View message source".
- **Outlook for Windows:** open the email, "File", "Save As" makes a `.msg` file.
- **Apple Mail:** "View", "Message", "Raw Source".

Eight switches do more:

- **`--contacts people.txt`** knows your suppliers, colleagues and boss, and notices when somebody copies them. It can also be a folder with their old emails.
- **`--online`** checks the signature itself, how old the names are, and who owns a Microsoft account. See [what it asks](#what---online-asks).
- **`--before older.eml`** compares it with an older email from the same person. That can show a stolen account.
- **`--inside`** checks an email that somebody sent on to you as an attachment.
- **`--known yourbank.com`** adds a name that you deal with. It then reports senders that only look like it.
- **`--headers-only`** doesn't look at the text, links and files.
- **`--trust filter.com`** names your company's filter, if the report took it for the sender.
- **`--my-company yourname.com`** needs no email. It checks if somebody can send in your company's name, and which look-alike names somebody has bought.

This is a supplier's address with one wrong letter:

```
python who_sent_this.py samples/fake-34-supplier.eml --contacts samples/contacts.txt
```

## Why another one

Many tools show these lines. This one first asks **who wrote them**.

- **The problem:** every mail server adds its lines on top, and everything below was already there when the email arrived. So a scammer can simply write "all checks passed" into the email.
- **What this does:** it finds the point where your own mail service took over, and only believes the results that this service wrote. The report shows that point.
- **What others do:** three small open-source tools that read the results line were compared on 27 December 2026. None of them checks who wrote it.

## What it looks at

| | |
|---|---|
| **SPF, DKIM and DMARC** | Did the sender's domain allow this email, and is that the name you see? |
| **Name and address** | Does the name show another address, a known company or invisible letters? Are there two senders? |
| **Shared servers** | Did the checks only pass because the company allows every Microsoft customer? |
| **Spam filters** | Did Microsoft or SpamAssassin already call it spam? |
| **Company names** | Does it call itself like one of 11,500 companies, but write from somewhere else, or from a name that only looks like theirs? |
| **Look-alikes** | `n0rthbank`, a letter from another alphabet, `northbank-secure`, or a real name in front of another one |
| **People you know** | Is it your boss's name with another address, or a supplier with one wrong letter? |
| **Money** | Does it say that a bank account has changed, or ask for gift cards? |
| **Links and files** | Does a link hide where it goes, or open a place where anyone can put a page? Is a file really a program? |
| **Links that hide** | In QR codes, PDFs, Word and Excel files, invites and zips |
| **Signature and age** | Only with `--online`: is the signature real, and was the name bought a few days ago? |
| **Answers** | Does your answer go to somebody else? |
| **Route** | Which servers it passed, what can be believed, and long waits. Times never change the answer. |

Each finding says how strong it is, and gives an honest reason why it could happen anyway.

## The four answers

- **This sender looks fake:** a strong sign, or small signs that don't fit in both the sender and the text.
- **Be careful:** something doesn't fit, but it often has an honest reason.
- **I can't tell:** nothing proves who sent it.
- **The address is real:** the owner of the address allowed the email. It can still be a scam.

## How often is it wrong?

The rules were locked, and then met emails that the newest checks had never seen. The honest ones were new to every rule, and some of the phishing emails had been used for older rules:

| Without internet | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|
| 1,500 honest emails | 0 | 1 (0.1%) | 1,499 (99.9%) | 0 |
| 1,500 phishing emails from 2026 | 679 (45%) | 762 (51%) | 0 | **59 (4%)** |
| The same, without the mark of Microsoft's spam filter | 679 (45%) | 602 (40%) | 16 (1%) | **203 (14%)** |

- **It took three tries.** In the first two, the honest emails got 30 and 130 wrong warnings. Both mistakes were fixed, and the honest line above comes from new emails. Three other sets of honest emails now get 0.2% to 1.8%.
- **One habit does much of the work.** About 7 of 10 emails that are called fake begin with random letters, a trick against spam filters. Scammers can stop doing that.
- **The honest emails** come from mailing lists of programmers. In private mailboxes, 2 of 56 honest emails get a warning. No bigger open collection was found.
- **Money:** in 49,994 real office emails, "a bank account has changed" was found 9 times. Seven of them really were about that, and the other two are fixed.
- **With `--online`:** in an earlier test, 187 of 300 honest emails got "The address is real" instead of "Can't tell", because their signature could be checked. Two more got a wrong warning.

[All details](results/results.md) are listed, with every month, 78 made-up samples and the ones it gets wrong.

## What it misses

- **Stolen accounts.** The email really comes from there, so every check passes. `--before` can show a change, and a new bank account gives a warning, but a careful thief gets through.
- **Old, clean addresses.** A scammer who buys a name and waits half a year looks like anybody else.
- **People it doesn't know.** "Your boss" with a free mailbox is only noticed with `--contacts`, or if the email wants gift cards.
- **What the text says.** It only knows a few English sentences about bank accounts and gift cards. Another friendly lie without a link passes.
- **Some pictures and files.** It can't read QR codes in WebP pictures and some JPEGs, or anything with a password. Real scams for the test had only three readable QR codes, so that part was mostly tested on made-up ones.
- **Attacks without an email.** A hacked website, a weak password or a hacked supplier has nothing to do with this tool.
- **Honest companies with an odd Microsoft account.** Offline, 5 of 32 would get a wrong "Be careful". With `--online`, Microsoft's answer cleared all five.
- **Emails that were sent on as normal text.** The first sender's hidden lines are lost then. Ask for the email as an attachment.
- **Yahoo, iCloud and company filters.** They were tested mostly with made-up emails, Gmail with 69 real ones.
- **A changed file.** Someone who gives you the file can change every line. Only a signature that `--online` calls real proves that nobody did.

## What `--online` asks

It's off by default. Then only names such as `northbank.example` leave your computer, never an address, a full link, the subject or the text. The report lists them. It never contacts a server that the email names. `--my-company` asks only dns.google, about your own name and up to 16 names that look like it.

- **dns.google:** the public key for a signature, and which servers get your company's email.
- **data.iana.org and the offices that register names:** on which day a name was bought. Some countries, such as Germany, don't say.
- **login.microsoftonline.com:** whether two names belong to the same customer.

These services can see your internet address and the name, as with every website you open.

## Safe with bad emails

- It reads at most 25 MB. It never opens a link or starts a file.
- To find hidden links, it reads pictures, PDFs, Office files and zips with its own small readers. They have limits for size, time and depth, and write nothing to your disk.
- The part that can go online is only loaded by `--online`. It has limits for time, size and the number of questions.
- Invisible letters and screen codes are shown as text. The page can't load or run anything.
- The tests feed it thousands of damaged emails and files, and texts that are built to make it hang.

## Tests

```
python -m unittest
```

`python build_page.py --serve` builds the page and shows it on your own computer. `node tests/browser_check.mjs` then checks all 88 made-up emails in the browser's Python, and the answers must be the same as the program's.

GitHub runs them on Linux and Windows, and [Gitleaks](https://github.com/gitleaks/gitleaks) looks for leaked passwords. To count the answers for a folder with your own emails, use `python tests/count_folder.py FOLDER`. It prints numbers only.

`python update_lists.py` gets new versions of the two large lists below. Without `--write`, it only shows what would change.

## Sources

- **Rules:** [RFC 9989](https://www.rfc-editor.org/rfc/rfc9989) (DMARC, the new version of May 2026), [RFC 8601](https://www.rfc-editor.org/rfc/rfc8601) (who may be believed), [RFC 7208](https://www.rfc-editor.org/rfc/rfc7208) (SPF), [RFC 6376](https://www.rfc-editor.org/rfc/rfc6376) and [RFC 8463](https://www.rfc-editor.org/rfc/rfc8463) (signatures), [RFC 9224](https://www.rfc-editor.org/rfc/rfc9224) (who registers a name), [RFC 7960](https://www.rfc-editor.org/rfc/rfc7960) (why honest emails fail), and [Microsoft's list of its own lines](https://learn.microsoft.com/en-us/defender-office-365/message-headers-eop-mdo).
- **Real emails for the test:** the [phishing corpus](https://monkey.org/~jose/phishing/) by Jose Nazario (CC BY 4.0), [Phishing Pot](https://github.com/rf-peixoto/phishing_pot) (CC BY-NC 4.0), the [SpamAssassin public corpus](https://spamassassin.apache.org/old/publiccorpus/), the [spam archive](http://untroubled.org/spam/) by Bruce Guenter, [PhishPLENS](https://zenodo.org/records/23579138) by Rząca, Matuszyński, Ł. Faber and K. Faber (CC BY 4.0), and the mailing lists of [Apache](https://lists.apache.org/) and [GNU](https://lists.gnu.org/). The office emails are the [Enron emails](https://www.cs.cmu.edu/~enron/), and `.msg` files came from the test folders of open-source mail programs too. The Gmail ones come from the test folders of open-source mail programs, mostly [ZK Email](https://github.com/zkemail). None of them are in this repository.
- **Company names:** [Wikidata](https://www.wikidata.org/), 27 December 2026, given away under [CC0](https://creativecommons.org/publicdomain/zero/1.0/).
- **Who owns a name:** the [Public Suffix List](https://publicsuffix.org/), version of 23 December 2026, under the [MPL 2.0](https://mozilla.org/MPL/2.0/). RFC 9989 asks the internet instead, so in rare cases the two disagree.
- **Python in the browser:** [Pyodide](https://pyodide.org), under the MPL 2.0. The build downloads it and checks its fingerprint.
- An AI model helped to build this project and to write the texts.
