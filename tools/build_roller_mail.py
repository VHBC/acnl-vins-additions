"""Sable's letter with the pattern roller: romfs Script/MailN/{To,Msg,From}/Mail_SP_VRoll.umsbt.

A special character's letter is three message files: To (the greeting, "To <name>," - the line break marks where the
name goes), Msg (the body), From (the signature). The game builds one with FUN_005cc160(mail, "Mail_SP_<name>",
to index, msg index, from index, receiver, stationery, kind, 0), as the Nintendo letter does (FUN_005c0e0c); native
port_dpages.cpp sends this one (the user, 2026-11-16: after laying designs by hand, Sable writes with the roller).
Made from the Nintendo letter's files: one message each, the same text in all three languages of the file.

The sender line the mailbox shows comes from the letter's kind (mail + 0x271): FUN_00758204 shows message
table[kind] (0x88e7f8, kinds 1..0x22) of Script/Str/SYS_2D_Mail.umsbt; 0x1e is "From Nintendo" and no kind names the
Able Sisters (the user's test). Sable's letter keeps the Nintendo
letter's kind 0x1e (a kind of its own, 0x23, crashed the game when the letter was opened: the reader at 0x758bbc takes
kinds >= 0x23 for a person's letter); glue MailKind at 0x758254 shows the message added here (SENDER_MSG) for a kind-0x1e
letter on plain lacy paper (stationery index 4; the Nintendo letter is on special paper), else stock: as
message 38 (none in the stock file), which native c_mail_sender fills with SENDER. Adding the message to
SYS_2D_Mail.umsbt did NOT work: the game checks the number against the file's own count and hangs (the user's test),
so that file is not written any more (sender_file is kept, unused, for the record).
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import build_title as bt
import msbt_edit as me

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = f"{ROOT}/work/rx/romfs/Script/MailN"
OUT = f"{ROOT}/mod/romfs/Script/MailN"
NAME = "Mail_SP_VRoll"
ITEM = bt.tag(17, 3, b"\0\0")                 # the attached item's name, as the Nintendo letter has it

TEXTS = {
    "To": [bt.u16("Dear \n,") + b"\0\0"],
    "Msg": [bt.u16("I keep seeing your patterns\nall over town. Laying them\none by one must be hard on\nyour back...so I made this\n")
            + ITEM + bt.u16(" for you.\nI hope it helps a little.") + b"\0\0"],
    "From": [me.text("From Sable")],
}


SENDER = "From the Able Sisters"
SENDER_MSG = 38                               # (the stock file has 38 messages; native glue.cpp MailKind)


def sender_file():
    d = open(f"{ROOT}/work/rx/romfs/Script/Str/SYS_2D_Mail.umsbt", "rb").read()
    ps = []
    for m in me.parts(d):
        if not m:
            ps.append(m)
            continue
        labels, raws = me.messages(m)
        assert len(raws) == SENDER_MSG, len(raws)
        names = [labels.get(i, f"{900 + i}") for i in range(len(raws))]
        k = 100
        while f"{k:03d}" in names:
            k += 1
        ps.append(me.rebuild(m, raws + [me.text(SENDER)], names + [f"{k:03d}"]))
    path = f"{ROOT}/mod/romfs/Script/Str/SYS_2D_Mail.umsbt"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(me.join(ps))
    print("wrote", path)


def main():
    for kind, raws in TEXTS.items():
        d = open(f"{SRC}/{kind}/Mail_SP_Nintendo.umsbt", "rb").read()
        ps = [me.rebuild(m, raws, [f"{i + 1:03d}" for i in range(len(raws))]) if m else m for m in me.parts(d)]
        os.makedirs(f"{OUT}/{kind}", exist_ok=True)
        path = f"{OUT}/{kind}/{NAME}.umsbt"
        open(path, "wb").write(me.join(ps))
        print("wrote", path)


if __name__ == "__main__":
    main()
