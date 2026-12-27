# Who sent this?

It reads an email and explains in plain words whether the sender looks fake. It needs only Python, never opens a link or a file, and works offline unless you ask for more.

![The report for a made-up email. It says that the sender looks fake, why, and which lines can be believed.](docs/report.png)

## Try it

It needs Python 3.10 or newer, and nothing to install. This opens the report in the picture:

```
python who_sent_this.py samples/fake-02-bank-written-pass.eml --open
```

For your own email, save it as an `.eml` file, or start it without a file and paste the lines:

- **Gmail:** open the email, three dots, "Show original".
- **Outlook on the web:** three dots, "View", "View message source".
- **Outlook for Windows:** open the email, "File", "Properties", "Internet headers".
- **Apple Mail:** "View", "Message", "Raw Source".

Five switches do more:

- **`--online`** checks the signature itself, how old the names are, and who owns a Microsoft account. See [what it asks](#what---online-asks).
- **`--before older.eml`** compares it with an older email from the same person. That can show a stolen account.
- **`--inside`** checks an email that somebody sent on to you as an attachment.
- **`--known yourbank.com`** adds a name that you deal with. It then reports senders that only look like it.
- **`--trust filter.com`** names your company's filter, if the report took it for the sender.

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
| **Company names** | Does it call itself like one of 10,900 companies, but write from somewhere else? |
| **Look-alikes** | `n0rthbank`, a letter from another alphabet, `northbank-secure`, or a real name in front of another one |
| **Links and files** | Does a link hide where it goes, or open a place where anyone can put a page? Is a file really a program? |
| **Signature and age** | Only with `--online`: is the signature real, and was the name bought a few days ago? |
| **Answers** | Does your answer go to somebody else? |
| **Route** | Which servers it passed, what can be believed, and long waits. Times never change the answer. |

Each finding says how strong it is, and gives an honest reason why it could happen anyway.

## The four answers

- **This sender looks fake:** a strong sign, or a failed check together with something else that doesn't fit.
- **Be careful:** something doesn't fit, but it often has an honest reason.
- **I can't tell:** nothing proves who sent it.
- **The address is real:** the owner of the address allowed the email. It can still be a scam.

## How often is it wrong?

The rules were locked, and then met 1,436 phishing emails from 2026 and 1,000 honest emails from mailing lists that they had never seen:

| Without internet | Looks fake | Be careful | Can't tell | Address is real |
|---|---|---|---|---|
| 1,000 honest emails | 0 | 6 (0.6%) | 994 (99%) | 0 |
| 1,436 phishing emails | 138 (10%) | 1,246 (87%) | 0 | **52 (4%)** |
| The same, without the mark of Microsoft's spam filter | 138 (10%) | 1,066 (74%) | 27 (2%) | **205 (14%)** |

- **The newest scams:** they pass every official check. Of 157 from December 2026, 126 (80%) passed as "The address is real" before this version looked at links and text, and 11 (7%) do now. Both without Microsoft's mark.
- **With `--online`:** 187 of 300 honest emails get "The address is real" instead of "Can't tell", because their signature could be checked. Two more got a wrong warning.
- **Private mailboxes:** on the first try, 5 of 56 honest emails got a warning and none was called fake. It's a small number, but no bigger open collection was found.
- **False alarms in the tests before:** 1 of 14,836 honest list emails and 1 of 79 from a university were called fake.

[All details](results/results.md) are listed, with every month, 71 made-up samples and the ones it gets wrong.

## What it misses

- **Stolen accounts.** The email really comes from there, so every check passes. `--before` can show a change, but a careful thief hides it.
- **Old, clean addresses.** A scammer who buys a name and waits half a year looks like anybody else.
- **Only a name.** "Your boss" with a free mailbox passes. The report only says that anyone can open one.
- **What the text says.** It doesn't judge the words, so a friendly lie without a link passes.
- **Honest companies with an odd Microsoft account.** Offline, 5 of 32 would get a wrong "Be careful". With `--online`, Microsoft's answer cleared all five.
- **Emails that were sent on as normal text.** The first sender's hidden lines are lost then. Ask for the email as an attachment.
- **Yahoo, iCloud and company filters.** They were tested mostly with made-up emails, Gmail with 69 real ones.
- **A changed file.** Someone who gives you the file can change every line. Only a signature that `--online` calls real proves that nobody did.

## What `--online` asks

It's off by default. Then only names such as `northbank.example` leave your computer, never an address, a full link, the subject or the text. The report lists them. It never contacts a server that the email names.

- **dns.google:** the public key for a signature, and which servers get your company's email.
- **data.iana.org and the offices that register names:** on which day a name was bought. Some countries, such as Germany, don't say.
- **login.microsoftonline.com:** whether two names belong to the same customer.

These services can see your internet address and the name, as with every website you open.

## Safe with bad emails

- It reads at most 25 MB, and only takes the text apart. It never opens a link, unpacks a file or loads a picture.
- The part that can go online is only loaded by `--online`. It has limits for time, size and the number of questions.
- Invisible letters and screen codes are shown as text. The page can't load or run anything.
- The tests feed it 2,500 damaged emails, and lines and texts that are built to make it hang.

## Tests

```
python -m unittest
```

GitHub runs them on Linux and Windows, and [Gitleaks](https://github.com/gitleaks/gitleaks) looks for leaked passwords. To count the answers for a folder with your own emails, use `python tests/count_folder.py FOLDER`. It prints numbers only.

## Sources

- **Rules:** [RFC 9989](https://www.rfc-editor.org/rfc/rfc9989) (DMARC, the new version of May 2026), [RFC 8601](https://www.rfc-editor.org/rfc/rfc8601) (who may be believed), [RFC 7208](https://www.rfc-editor.org/rfc/rfc7208) (SPF), [RFC 6376](https://www.rfc-editor.org/rfc/rfc6376) and [RFC 8463](https://www.rfc-editor.org/rfc/rfc8463) (signatures), [RFC 9224](https://www.rfc-editor.org/rfc/rfc9224) (who registers a name), [RFC 7960](https://www.rfc-editor.org/rfc/rfc7960) (why honest emails fail), and [Microsoft's list of its own lines](https://learn.microsoft.com/en-us/defender-office-365/message-headers-eop-mdo).
- **Real emails for the test:** the [phishing corpus](https://monkey.org/~jose/phishing/) by Jose Nazario (CC BY 4.0), [Phishing Pot](https://github.com/rf-peixoto/phishing_pot) (CC BY-NC 4.0), the [SpamAssassin public corpus](https://spamassassin.apache.org/old/publiccorpus/), the [spam archive](http://untroubled.org/spam/) by Bruce Guenter, [PhishPLENS](https://zenodo.org/records/23579138) by Rząca, Matuszyński, Ł. Faber and K. Faber (CC BY 4.0), and the mailing lists of [Apache](https://lists.apache.org/) and [GNU](https://lists.gnu.org/). The Gmail ones come from the test folders of open-source mail programs, mostly [ZK Email](https://github.com/zkemail). None of them are in this repository.
- **Company names:** [Wikidata](https://www.wikidata.org/), 27 December 2026, given away under [CC0](https://creativecommons.org/publicdomain/zero/1.0/).
- **Who owns a name:** the [Public Suffix List](https://publicsuffix.org/), version of 23 December 2026, under the [MPL 2.0](https://mozilla.org/MPL/2.0/). RFC 9989 asks the internet instead, so in rare cases the two disagree.
- An AI model helped to build this project and to write the texts.
