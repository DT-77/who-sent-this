"""Codes and links in made-up files. The small pictures were drawn for these tests."""
import base64
import io
import random
import time
import unittest
import zipfile
import zlib

from checker import files, judge, qr, text

LINK = (
    "iVBORw0KGgoAAAANSUhEUgAAAGMAAABjAQAAAACnQIM4AAABF0lEQVR42q1UsY3EIBBcPwHZuQEk2nC2LeEG7KMB0xIZbVhyAzgjsLy/zu6iIT"
    "jkBGk0O7MzmOTj7PSb20Xko7hZiOz+R5/n+0bXqrDsBvFSADJYtwot1g0dyKAaupB+4y7kKj6pt4J1Erm56Ae9K921sJp6dga3RCyp+TcDzo2k"
    "slFYYMRZ1NFxCq1wejkqK63iAXLIJjZzk0Fbkm2S97QHq4ECzln82VSkiYI4+Uj5CWhG01NzL9boJULveR+10ZYC0jlqN5rZrCTUkGXSuf4sBu"
    "YemMaipuD0p0thOm57jQL76TWjqp3HrVNHUq0WAL+jlKWSqsXI2+5DltiBjI3GRsRY582+TtfQ8zbbsbE5Be7z13/Ff41nbB3kA/oHAAAAAElF"
    "TkSuQmCC"
)
JPEG = (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYV"
    "pQYEpRUk//wAALCAB0AHQBAREA/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIh"
    "MUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhI"
    "WGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/9oACAEBAAA/APTq"
    "KKKKKKKKKKKKKKK8J8GeEf8AhKvtn+n/AGT7Ls/5Y+Zu3bv9oY+7+tdR/wAKj/6j3/kp/wDZ0f8ACo/+o9/5Kf8A2dHwY/5jP/bD/wBqUf8ACo"
    "/+o9/5Kf8A2dH/ACSv/qK/2p/2w8vy/wDvrOfM9sY966fxn4R/4Sr7H/p/2T7Lv/5Y+Zu3bf8AaGPu/rXT1zHgzxd/wlX2z/QPsn2XZ/y28zdu"
    "3f7Ix939a8w8GeEf+Eq+2f6f9k+y7P8Alj5m7du/2hj7v611H/Co/wDqPf8Akp/9nR/wqP8A6j3/AJKf/Z0fBj/mM/8AbD/2pXp1FeY/Bj/mM/"
    "8AbD/2pXmFen/Bj/mM/wDbD/2pR8GP+Yz/ANsP/alcv4z8I/8ACK/Y/wDT/tf2rf8A8sfL27dv+0c/e/Suo/5JX/1Ff7U/7YeX5f8A31nPme2M"
    "e9cv4z8I/wDCK/Y/9P8Atf2rf/yx8vbt2/7Rz979K5ivp2vMfgx/zGf+2H/tSvMK9P8Agx/zGf8Ath/7Uo+DH/MZ/wC2H/tSvTqK8x+DH/MZ/w"
    "C2H/tSj/hUf/Ue/wDJT/7Oun8GeEf+EV+2f6f9r+1bP+WPl7du7/aOfvfpXMfBj/mM/wDbD/2pXL+M/F3/AAlX2P8A0D7J9l3/APLbzN27b/sj"
    "H3f1rqP+Sqf9Qr+y/wDtv5nmf984x5fvnPtR8GP+Yz/2w/8AalHwY/5jP/bD/wBqV0/gzxd/wlX2z/QPsn2XZ/y28zdu3f7Ix939a5j4Mf8AMZ"
    "/7Yf8AtSj/AIVH/wBR7/yU/wDs66fwZ4R/4RX7Z/p/2v7Vs/5Y+Xt27v8AaOfvfpXMfBj/AJjP/bD/ANqV6dRXmP8AwqP/AKj3/kp/9nR/wqP/"
    "AKj3/kp/9nR/wqP/AKj3/kp/9nXT+DPCP/CK/bP9P+1/atn/ACx8vbt3f7Rz979K5j/klf8A1Ff7U/7YeX5f/fWc+Z7Yx70fBj/mM/8AbD/2pR"
    "8GP+Yz/wBsP/aldP4M8I/8Ir9s/wBP+1/atn/LHy9u3d/tHP3v0o8GeEf+EV+2f6f9r+1bP+WPl7du7/aOfvfpXMf8Kj/6j3/kp/8AZ0f8Kj/6"
    "j3/kp/8AZ0f8Kj/6j3/kp/8AZ10/gzwj/wAIr9s/0/7X9q2f8sfL27d3+0c/e/SunorzH/klf/UV/tT/ALYeX5f/AH1nPme2Me9HwY/5jP8A2w"
    "/9qV0/gzxd/wAJV9s/0D7J9l2f8tvM3bt3+yMfd/WvMPGfhH/hFfsf+n/a/tW//lj5e3bt/wBo5+9+len+DPF3/CVfbP8AQPsn2XZ/y28zdu3f"
    "7Ix939a8w8Z+Ef8AhFfsf+n/AGv7Vv8A+WPl7du3/aOfvfpXu1eY/Gf/AJg3/bf/ANp1y/gzxd/wiv2z/QPtf2rZ/wAtvL27d3+yc/e/Sjxn4u"
    "/4Sr7H/oH2T7Lv/wCW3mbt23/ZGPu/rXp/jPxd/wAIr9j/ANA+1/at/wDy28vbt2/7Jz979K5j/klf/UV/tT/th5fl/wDfWc+Z7Yx70fBj/mM/"
    "9sP/AGpXp1FeY/8AC3P+oD/5N/8A2FH/AAtz/qA/+Tf/ANhXT+M/F3/CK/Y/9A+1/at//Lby9u3b/snP3v0rzDxn4R/4RX7H/p/2v7Vv/wCWPl"
    "7du3/aOfvfpXp/jPwj/wAJV9j/ANP+yfZd/wDyx8zdu2/7Qx939a5j/hbn/UB/8m//ALCun8Z+Ef8AhKvsf+n/AGT7Lv8A+WPmbt23/aGPu/rX"
    "Mf8AJVP+oV/Zf/bfzPM/75xjy/fOfaj/AIVH/wBR7/yU/wDs6P8AhUf/AFHv/JT/AOzrl/Gfi7/hKvsf+gfZPsu//lt5m7dt/wBkY+7+ten+DP"
    "CP/CK/bP8AT/tf2rZ/yx8vbt3f7Rz979KPBnhH/hFftn+n/a/tWz/lj5e3bu/2jn736V09Fcx4z8I/8JV9j/0/7J9l3/8ALHzN27b/ALQx939a"
    "5j/kqn/UK/sv/tv5nmf984x5fvnPtR/ySv8A6iv9qf8AbDy/L/76znzPbGPej/hUf/Ue/wDJT/7Oj/hbn/UB/wDJv/7Cj4Mf8xn/ALYf+1K5fw"
    "Z4u/4RX7Z/oH2v7Vs/5beXt27v9k5+9+ldR/ySv/qK/wBqf9sPL8v/AL6znzPbGPeun8GeLv8AhKvtn+gfZPsuz/lt5m7du/2Rj7v614TX07XM"
    "eM/F3/CK/Y/9A+1/at//AC28vbt2/wCyc/e/SuY+DH/MZ/7Yf+1K9OorzH/hUf8A1Hv/ACU/+zrp/GfhH/hKvsf+n/ZPsu//AJY+Zu3bf9oY+7"
    "+teYeM/F3/AAlX2P8A0D7J9l3/APLbzN27b/sjH3f1r0/wZ4R/4RX7Z/p/2v7Vs/5Y+Xt27v8AaOfvfpXMf8lU/wCoV/Zf/bfzPM/75xjy/fOf"
    "aun8Z+Lv+EV+x/6B9r+1b/8Alt5e3bt/2Tn736VzHwY/5jP/AGw/9qUf8lU/6hX9l/8AbfzPM/75xjy/fOfaj/hbn/UB/wDJv/7Cj/klf/UV/t"
    "T/ALYeX5f/AH1nPme2Me9cv4z8Xf8ACVfY/wDQPsn2Xf8A8tvM3btv+yMfd/WvT/BnhH/hFftn+n/a/tWz/lj5e3bu/wBo5+9+lHgzwj/wiv2z"
    "/T/tf2rZ/wAsfL27d3+0c/e/SunorzH/AIVH/wBR7/yU/wDs66fwZ4R/4RX7Z/p/2v7Vs/5Y+Xt27v8AaOfvfpXT1zHgzwj/AMIr9s/0/wC1/a"
    "tn/LHy9u3d/tHP3v0rwmvT/gx/zGf+2H/tSvTq5jxn4R/4Sr7H/p/2T7Lv/wCWPmbt23/aGPu/rXmHgzwj/wAJV9s/0/7J9l2f8sfM3bt3+0Mf"
    "d/Wuo/4VH/1Hv/JT/wCzo+DH/MZ/7Yf+1K6fxn4R/wCEq+x/6f8AZPsu/wD5Y+Zu3bf9oY+7+tHgzxd/wlX2z/QPsn2XZ/y28zdu3f7Ix939a6"
    "eivCfBnhH/AISr7Z/p/wBk+y7P+WPmbt27/aGPu/rXUf8ACo/+o9/5Kf8A2dH/AAqP/qPf+Sn/ANnR8GP+Yz/2w/8Aalcv4z8I/wDCK/Y/9P8A"
    "tf2rf/yx8vbt2/7Rz979K9P8Z+Ef+Eq+x/6f9k+y7/8Alj5m7dt/2hj7v6109eY/8kr/AOor/an/AGw8vy/++s58z2xj3o+DH/MZ/wC2H/tSun"
    "8GeEf+EV+2f6f9r+1bP+WPl7du7/aOfvfpXMfBj/mM/wDbD/2pXp1eY/Bj/mM/9sP/AGpXp1FeY/Bj/mM/9sP/AGpXmFen/Bj/AJjP/bD/ANqU"
    "fBj/AJjP/bD/ANqV0/jPxd/wiv2P/QPtf2rf/wAtvL27dv8AsnP3v0rmP+FR/wDUe/8AJT/7OuX8GeEf+Eq+2f6f9k+y7P8Alj5m7du/2hj7v6"
    "11H/Co/wDqPf8Akp/9nXmFen/8Kj/6j3/kp/8AZ0fBj/mM/wDbD/2pR/wtz/qA/wDk3/8AYV0/gzwj/wAIr9s/0/7X9q2f8sfL27d3+0c/e/Su"
    "norzH4Mf8xn/ALYf+1KP+FR/9R7/AMlP/s66fwZ4R/4RX7Z/p/2v7Vs/5Y+Xt27v9o5+9+lcx8GP+Yz/ANsP/alcv4z8I/8ACK/Y/wDT/tf2rf"
    "8A8sfL27dv+0c/e/Suo/4W5/1Af/Jv/wCwrl/BnhH/AISr7Z/p/wBk+y7P+WPmbt27/aGPu/rXp/gzwj/wiv2z/T/tf2rZ/wAsfL27d3+0c/e/"
    "SvMPGfi7/hKvsf8AoH2T7Lv/AOW3mbt23/ZGPu/rXUfGf/mDf9t//adcv4M8I/8ACVfbP9P+yfZdn/LHzN27d/tDH3f1r0/xn4R/4Sr7H/p/2T"
    "7Lv/5Y+Zu3bf8AaGPu/rR4M8I/8Ir9s/0/7X9q2f8ALHy9u3d/tHP3v0rp6K8x/wCFR/8AUe/8lP8A7Oj/AIVH/wBR7/yU/wDs6P8AhUf/AFHv"
    "/JT/AOzrp/BnhH/hFftn+n/a/tWz/lj5e3bu/wBo5+9+lHgzwj/wiv2z/T/tf2rZ/wAsfL27d3+0c/e/SjwZ4R/4RX7Z/p/2v7Vs/wCWPl7du7"
    "/aOfvfpXMf8Kj/AOo9/wCSn/2dH/Co/wDqPf8Akp/9nXT+DPCP/CK/bP8AT/tf2rZ/yx8vbt3f7Rz979K6euY8Z+Ef+Eq+x/6f9k+y7/8Alj5m"
    "7dt/2hj7v6109cx4M8I/8Ir9s/0/7X9q2f8ALHy9u3d/tHP3v0rp6KKKKKKKKKKKKKKK/9k="
)
GIF = (
    "R0lGODdhVwBXAIEAAAAAAP///wAAAAAAACwAAAAAVwBXAEAI/wADCBxIsKDBgwgTKlzIsKFAABAjSpxIcSDFiAkxIrzIseJCjQE6WoRoEGRJkh"
    "9RhuQ4EgDDjjBVgpwps6bLhzFFprxJMKfHnhMzBi1I8+JLljgltiz6s+hSmzoV5jzJM6pQmE+x7nS4sirUoV2zRv15lGfZllTFgk1LdO3Gr0qT"
    "XnX61mzSqTt9gtUbF2hftn65Ch5MuLBDpnvhNoWL9m5iuwcR95VMVq7lsI4nqzQsmC9gzmcvU3682KjozZcJlzbZFnLW11tjY+4q+art1rBnz+"
    "VrszHtx75ZB5Y9lvFpr7ypCv8sWznShqvdgp5Ovbr169idJ8+8PHVr3qgjh/+/rZv7eNyHzw//rRl5cfe9zSMPzZ5ufen2R89vzn+9feZSqaeW"
    "T8HFN5t+eAUIGXgLSpdbgaYpmCCEu/31XUxc5acYaRy259uHg0Xnmnd+1dYfYKU9eKFW4jU4YotWHVcZjM95dmJdEKYon4jZSWigduTNWKGNB2"
    "64X5EvdudfjcYhOWCM7NH3nor3RagklSgymSRwOK4IpXZEMghkl+v1aOaZaKap5ppstunmm3CqxqCR5IGpF31ShvcletAJSGKQej5X541LWmmk"
    "hh7KB2KLAy6q5JUycqlgoyQ+6ieSOk6qaKQRUsjpf2TiySeoZRK66KCFnvpnqHWJeZynmILT5yaRqsbZJ4F8oimcqyWqN6N+ZU34aqsO7lgsjS"
    "zCaueWuN4Ka4LvZbrrpdE2OSWnT1KrpYlVPtuhkOm1Zymz3KKaZaJREptsrqsymlmOvt7Jank+dvqptizSSia34NLrqLX4wgsfs6jyG3C4AiMK"
    "7bE9Zjqmu+my6fCKgFpYb5gGXuvkvABWfO6e9PZb67kfC8puxBVLKymCJqO8r5ZUYvwilqPC/K6XNtebp6Hk/niyvhCL2qu9Om+qqbPqikyx0U"
    "PKWyWU/U47s61UV2311WcGBAA7"
)
PAY = (
    "iVBORw0KGgoAAAANSUhEUgAAAIcAAACHAQAAAAAUnHenAAAB3UlEQVR42r1Wu43jMBAdHQNmUgME2AYztiQ1oE8DckvM2AYBNiBlDAjOPWqNC/"
    "aScbArGIYseMCZ9xsRf7sa/dyTSmSWkjnSFOpMtP6h79f/T6hubMiZWdct0sJVWDVrM2ozlHwXewcjryKdRpeP8FGVPV1dPe9ayasw1+wUR9x8"
    "MFfHML4/Ygwf/NEe0VJwHDfZWVOwL6ah8OVUc1K+yCXS+fSd5SFIO2xEW1E306rtrpOw6iTwmxmFhXcvxJBxytj5ss2nUecm5atuwV6QB6lG0g"
    "5fxRBlDgCwDkVadXBaAWDBQfaOYjScOrpZ+PIZdAvnWiLM+LgyyvmqE9vdp4lV6zDKvZwv3xXVSO3SDhnae5C3uJmikC+gAWGA5a7GJk6b0cEj"
    "Bt+w8yHmq8ddtCfICur0SZwbQK+jcUc5X9B5vnR+RdqiGYKVVml19tHy7o04bfgV8uUSjHkRiJN2eESanzyE7DlKdYj/34+/QPGlpblxgSmNuO"
    "463J2YL2QU1FvMSmYkafaO2t5f/nL9tzh7//nLbOhTmvO2AYqiTkpLqB/sFA1FWWzbTeqUvvUef4EvIs3iKvv2l4N6P9iVR+kuW3WPRPlcU0Ta"
    "E5AUs9x35fr2F9AQIv+Lb0R/AQ3cOkazLFrKAAAAAElFTkSuQmCC"
)
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TOP = ("Received: from mail.harbour.example (mail.harbour.example. [192.0.2.7]) by mx.google.com with ESMTPS id a1; "
       "Mon, 21 Dec 2026 01:00:04 -0800\nAuthentication-Results: mx.google.com; dkim=pass header.i=@harbour.example; "
       "spf=pass smtp.mailfrom=x@harbour.example; dmarc=pass header.from=harbour.example\n"
       "From: Kim <kim@harbour.example>\nTo: sam@northbank.example\nSubject: Hi\n"
       'Content-Type: multipart/mixed; boundary="x"\n\n--x\nContent-Type: text/plain\n\nHello\n')


def email(kind, name, data):
    data = base64.b64encode(data).decode() if isinstance(data, bytes) else data
    return (TOP + f'--x\nContent-Type: {kind}; name="{name}"\nContent-Disposition: attachment; filename="{name}"\n'
            f"Content-Transfer-Encoding: base64\n\n{data}\n--x--\n").encode()


def hosts(data):
    return [link.where() for link in text.read(data).links]


def box(**items):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as file:
        for name, content in items.items():
            file.writestr(name.replace("__", "/").replace("_DOT_", "."), content)
    return out.getvalue()


def pdf(*streams, plain=b""):
    out = b"%PDF-1.7\n" + plain
    for number, (about, data) in enumerate(streams, 1):
        out += b"%d 0 obj\n<<%s /Length %d>>\nstream\n%s\nendstream\nendobj\n" % (number, about, len(data), data)
    return out


class Codes(unittest.TestCase):
    def test_pictures(self):
        for data, kind, host in ((LINK, "png", "login.northbank-help.example"), (JPEG, "jpeg", "jpeg.example"),
                                 (GIF, "gif", "gif.example")):
            self.assertEqual(hosts(email("image/" + kind, "a." + kind, data)), [host + ", in a QR code in a picture"])
        # the name and the kind don't have to be true
        self.assertEqual(len(hosts(email("application/octet-stream", "a.bin", LINK))), 1)

    def test_picture_inside_the_page(self):
        page = TOP.replace("multipart/mixed; boundary=\"x\"", "text/html").partition("\n\n")[0]
        page += f"\n\n<p>Scan this:</p><img src=\"data:image/png;base64,{LINK}\">"
        self.assertEqual(hosts(page.encode()), ["login.northbank-help.example, in a QR code in a picture"])

    def test_made_of_letters(self):
        import checker.pictures as pictures
        width, height, dots = pictures.read(base64.b64decode(LINK))
        rows = [[dots[(y * 3 + 1) * width + x * 3 + 1] < 128 for x in range(width // 3)] for y in range(height // 3)]
        double = "\n".join("".join("\u2588\u2588" if dark else "  " for dark in row) for row in rows)
        half = "\n".join("".join(" \u2580\u2584\u2588"[a + 2 * b] for a, b in zip(rows[y], rows[y + 1]))
                         for y in range(0, len(rows) - 1, 2))
        for drawing in (double, half):
            found = files.Found()
            found.drawn("Please scan:\n" + drawing + "\nThank you")
            self.assertEqual([url for url, _ in found.links], ["https://login.northbank-help.example/a"])

    def test_the_report(self):
        report = judge.read(email("image/png", "a.png", LINK))
        self.assertEqual(report.answer, "careful")
        self.assertIn("A link hides in a QR code", [f.title for f in report.findings])

    def test_who_gets_the_money(self):
        report = judge.read(email("image/png", "a.png", PAY))
        self.assertIn("A QR code in it pays EXAMPLE TRADING", [f.title for f in report.findings])
        self.assertEqual(files._payee("BCD\n002\n1\nSCT\nABCDEF\nJo Harbour\nXX00\nEUR9"), "Jo Harbour")

    def test_repair(self):
        rng = random.Random(4)
        for extra in (10, 18, 30):
            data = [rng.randrange(256) for _ in range(40)]
            rest = data + [0] * extra
            rule = [1]
            for i in range(extra):
                rule = [a ^ qr._times(b, qr.POWER[i]) for a, b in zip(rule + [0], [0] + rule)]
            for i in range(40):
                first = rest[i]
                for j, number in enumerate(rule):
                    rest[i + j] ^= qr._times(first, number)
            block = data + rest[40:]
            for place in rng.sample(range(40 + extra), extra // 2):
                block[place] ^= rng.randrange(1, 256)
            self.assertEqual(qr.repair(block, extra), data)


class Documents(unittest.TestCase):
    def test_pdf(self):
        link = b"<</S/URI/URI(https://pay\\056evil.example/\\(a\\))>>"
        packed = (b"/Type/ObjStm/Filter/FlateDecode", zlib.compress(b"<</S/URI/URI<68747470733a2f2f6865782e6578616d706c65>>"))
        self.assertEqual(hosts(email("application/pdf", "a.pdf", pdf(packed, plain=link))),
                         ["pay.evil.example, in the PDF", "hex.example, in the PDF"])
        picture = (b"/Subtype /Image /Filter /DCTDecode /Width 1 /Height 1", base64.b64decode(JPEG))
        self.assertEqual(hosts(email("application/pdf", "a.pdf", pdf(picture))), ["jpeg.example, in a QR code in the PDF"])

    def test_only_dots_in_a_pdf(self):
        from checker import pictures
        width, height, dots = pictures.read(base64.b64decode(LINK))
        for name, data in ((b"/DeviceGray", dots), (b"/DeviceRGB", bytes(v for v in dots for _ in "rgb"))):
            about = b"/Subtype /Image /Filter /FlateDecode /BitsPerComponent 8 /Width %d /Height %d /ColorSpace " % (width, height)
            self.assertEqual(hosts(email("application/pdf", "a.pdf", pdf((about + name, zlib.compress(data))))),
                             ["login.northbank-help.example, in a QR code in the PDF"])

    def test_locked_pdf(self):
        report = judge.read(email("application/pdf", "bill.pdf", b"%PDF-1.7\ntrailer <</Encrypt 9 0 R>>"))
        self.assertIn("A file in it is locked", [f.title for f in report.findings])
        self.assertEqual(report.answer, "clear")  # banks do this too

    def test_word(self):
        rel = ('<Relationships><Relationship Id="a" Type="http://x/relationships/{}" Target="https://word.example/a&amp;b" '
               'TargetMode="External"/></Relationships>')
        items = {"[Content_Types]_DOT_xml": "", "word___rels__document_DOT_xml_DOT_rels": rel.format("hyperlink"),
                 "word__media__a_DOT_png": base64.b64decode(LINK)}
        data = box(**items)
        self.assertIn("login.northbank-help.example, in a QR code in the document", hosts(email(WORD, "a.docx", data)))
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as file:
            file.writestr("[Content_Types].xml", "")
            file.writestr("word/_rels/settings.xml.rels", rel.format("attachedTemplate"))
            file.writestr("word/vbaProject.bin", "x")
        report = judge.read(email(WORD, "a.docx", out.getvalue()))
        titles = [f.title for f in report.findings]
        self.assertIn("A document loads something from the internet", titles)
        self.assertIn("A file in it can hide something", titles)

    def test_zip(self):
        self.assertEqual(judge.read(email("application/zip", "a.zip", box(invoice_DOT_exe="x"))).answer, "fake")
        self.assertEqual(judge.read(email("application/zip", "a.zip", box(photo_DOT_jpg="x"))).answer, "clear")

    def test_invite_page_and_phone(self):
        invite = b"BEGIN:VCALENDAR\r\nDESCRIPTION:Join https://meet.exam\r\n ple/a\\nBye\r\nEND:VCALENDAR"
        self.assertEqual(hosts(email("text/calendar", "a.ics", invite)), ["meet.example, in the invite"])
        page = b"<form action=https://evil.example/x><input type=password></form>"
        self.assertEqual(hosts(email("text/html", "a.html", page)), ["evil.example, in the attached page"])
        report = judge.read(email("application/x-apple-aspen-config", "Mail.mobileconfig", b"<plist/>"))
        self.assertIn("A file in it changes the settings of a phone", [f.title for f in report.findings])


class Hostile(unittest.TestCase):
    def test_small_files_that_unpack_to_huge_ones(self):
        dots = (b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + (60000).to_bytes(4, "big") * 2 + b"\x08\x02\0\0\0" + b"\0" * 4)
        many = zlib.compress(bytes(200_000_000), 9)
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as file:
            file.writestr("[Content_Types].xml", "")
            for i in range(20):
                file.writestr(f"word/_rels/{i}.rels", bytes(20_000_000))
        for kind, data in (("image/png", dots), ("application/pdf", pdf(*[(b"/Type/ObjStm/Filter/FlateDecode", many)] * 20)),
                           (WORD, out.getvalue())):
            data, start = email(kind, "a", data), time.perf_counter()
            judge.read(data)
            self.assertLess(time.perf_counter() - start, 8, kind)

    def test_damaged_files(self):
        rng = random.Random(7)
        good = [base64.b64decode(x) for x in (LINK, JPEG, GIF, PAY)]
        good += [pdf((b"/Subtype /Image /Filter /DCTDecode", good[1]), plain=b"/URI(https://a.example)"),
                 box(a_DOT_rels="<Relationship Target='https://a.example' TargetMode='External'/>")]
        for data in good:
            for _ in range(60):
                bad = bytearray(data)
                for _ in range(rng.randrange(1, 12)):
                    bad[rng.randrange(len(bad))] = rng.randrange(256)
                files.look("a", "", bytes(bad[:rng.randrange(len(bad) // 2, len(bad) + 1)]), files.Found(1))

    def test_many_pictures(self):
        found = files.Found()
        for _ in range(100):
            found.picture(base64.b64decode(LINK))
        self.assertEqual(found.unread, 100 - files.MAX_PICTURES)


if __name__ == "__main__":
    unittest.main()
