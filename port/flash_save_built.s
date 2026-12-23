FLASH_BASE	equ	$15000E
; Mission Log flash journal for the S29AL016.
; ROM entries copy the driver to RAM, then run it there. Flash command cycles
; never execute from the array. Address zero is never used.

	org	FLASH_BASE

SAVE_BUF	equ	$00FF9C40
SAVE_LEN	equ	2901
; $FF1600-$FF19FF had no game writes and no absolute game references.
; The nametable interleaver uses $FFF600 as a bit map, so flash state cannot live there.
CTX		equ	$00FF1600
HDR		equ	$00FF1630
DRIVER_RAM	equ	$00FFF640
BANK_A		equ	$00004000
BANK_B		equ	$00006000
U1		equ	$00000AAA
U2		equ	$00000554
RESET_CMD	equ	$000000AA

; Context layout at CTX:
; +0  qualified byte
; +1  active bank, $FF if none
; +2  generation long
; +6  last result word
; +8  dirty byte
; +10 probe QRY words, 8 bytes
; +18 maker, device, protA, protB
; +24 array sentinel from $000004, saved before a command
; +26 array sentinel from $008000, saved before a command
; Result codes: 0 ok, 1 identical, 2 write failed, 3 equal generations,
; 4 probe failed, 5 storage needs initialize, 6 flash busy, 7 game checksum.

flash_boot:
	bsr	copy_driver
	bne.s	.skip
	jsr	DRIVER_RAM+ram_probe-ram_base
	bsr	flash_diag
.skip:
	jmp	$00002B66.l

; Replaces tst.w $C00004 at the common boot path after RAM init.
flash_early:
	movem.l	d0-d7/a0-a6,-(a7)
	bsr	copy_driver
	bne.s	.replay
	jsr	DRIVER_RAM+ram_load-ram_base
.replay:
	movem.l	(a7)+,d0-d7/a0-a6
	tst.w	$00C00004.l
	rts

flash_load:
	jsr	$00010966.l
	movem.l	d0-d7/a0-a6,-(a7)
	bsr	copy_driver
	bne.s	.out
	jsr	DRIVER_RAM+ram_load-ram_base
.out:
	movem.l	(a7)+,d0-d7/a0-a6
	rts

flash_store:
	jsr	$00010960.l
	movem.l	d0-d7/a0-a6,-(a7)
	bsr	copy_driver
	bne.s	.out
	jsr	DRIVER_RAM+ram_store-ram_base
	move.w	CTX+6.l,d0
	cmpi.w	#1,d0
	beq.s	.out
	tst.w	d0
	beq.s	.out
	bsr	session_notice
.out:
	movem.l	(a7)+,d0-d7/a0-a6
	rts

; Returns Z if the RAM copy matches the ROM driver.
copy_driver:
	lea	ram_base,a0
	lea	DRIVER_RAM.l,a1
	move.w	#(ram_end-ram_base)-1,d0
	bmi.s	.done
.copy:
	move.b	(a0)+,(a1)+
	dbra	d0,.copy
	lea	ram_base,a0
	lea	DRIVER_RAM.l,a1
	move.w	#(ram_end-ram_base)-1,d0
.check:
	cmpm.b	(a0)+,(a1)+
	bne.s	.bad
	dbra	d0,.check
.done:
	moveq	#0,d0
	rts
.bad:
	clr.b	CTX.l
	moveq	#1,d0
	rts

; ---------------------------------------------------------------------------
; RAM driver. Copied before use. Internal calls use bsr so the copy can run
; at DRIVER_RAM.
; ---------------------------------------------------------------------------
	even
ram_base:

ram_probe:
	movem.l	d0-d7/a0-a2,-(a7)
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	clr.b	CTX.l
	move.w	#$0004,CTX+6.l
	; Sentinels: reset vector word and a word in SA3.
	move.w	$00000004.l,d6
	move.w	$00008000.l,d7
	move.w	$00000020.l,CTX+10.l
	move.w	$00000022.l,CTX+12.l
	move.w	$00000024.l,CTX+14.l
	move.w	$0000004E.l,CTX+16.l
	move.w	#$0098,RESET_CMD.l
	move.w	$00000020.l,d0
	move.w	$00000022.l,d1
	move.w	$00000024.l,d2
	move.w	$0000004E.l,d3
	move.w	#$00F0,RESET_CMD.l
	cmp.w	$00000004.l,d6
	bne	.fail
	cmp.w	$00008000.l,d7
	bne	.fail
	cmp.w	CTX+10.l,d0
	beq	.fail
	cmpi.w	#$0051,d0
	bne	.fail
	cmpi.w	#$0052,d1
	bne	.fail
	cmpi.w	#$0059,d2
	bne	.fail
	cmpi.w	#$0015,d3
	bne	.fail
	move.w	d0,CTX+10.l
	move.w	d1,CTX+12.l
	move.w	d2,CTX+14.l
	move.w	d3,CTX+16.l
	bsr	unlock
	move.w	#$0090,U1.l
	move.w	$00000000.l,d0
	andi.w	#$00FF,d0
	move.w	$00000002.l,d1
	move.w	BANK_A+4.l,d2
	andi.w	#$00FF,d2
	move.w	BANK_B+4.l,d3
	andi.w	#$00FF,d3
	move.w	#$00F0,RESET_CMD.l
	move.b	d0,CTX+18.l
	move.w	d1,CTX+20.l
	move.b	d2,CTX+22.l
	move.b	d3,CTX+23.l
	cmp.w	$00000004.l,d6
	bne	.fail
	cmpi.w	#$0001,d0
	bne	.fail
	cmpi.w	#$2249,d1
	bne	.fail
	tst.w	d2
	bne	.fail
	tst.w	d3
	bne	.fail
	st	CTX.l
	clr.w	CTX+6.l
	bra.s	.out
.fail:
	move.w	#$00F0,RESET_CMD.l
	clr.b	CTX.l
.out:
	move.w	(a7)+,sr
	movem.l	(a7)+,d0-d7/a0-a2
	rts

ram_load:
	movem.l	d0-d7/a0-a6,-(a7)
	tst.b	CTX.l
	bne.s	.scan
	bsr	ram_probe
	tst.b	CTX.l
	beq.s	.out
.scan:
	bsr	pick_latest
	tst.l	d0
	beq.s	.out
	; d0 generation, a0 payload
	move.l	d0,CTX+2.l
	lea	SAVE_BUF.l,a1
	move.w	#SAVE_LEN-1,d1
.copy:
	move.b	(a0)+,(a1)+
	dbra	d1,.copy
.out:
	movem.l	(a7)+,d0-d7/a0-a6
	rts

ram_store:
	movem.l	d0-d7/a0-a3,-(a7)
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	bsr	quiesce
	tst.b	CTX.l
	bne.s	.scan
	bsr	ram_probe
	tst.b	CTX.l
	beq	.restore
.scan:
	bsr	pick_latest
	cmpi.w	#3,CTX+6.l
	beq	.restore
	lea	SAVE_BUF.l,a0
	bsr	game_check
	tst.w	d0
	bne	.badsum
	bsr	pick_latest
	; Compare against the newest payload when one exists.
	tst.l	d0
	beq.s	.fresh
	lea	SAVE_BUF.l,a1
	move.w	#SAVE_LEN-1,d2
.cmp:
	cmpm.b	(a0)+,(a1)+
	bne.s	.fresh
	dbra	d2,.cmp
	move.w	#$0001,CTX+6.l		; identical, skipped
	bra	.restore
.fresh:
	cmpi.l	#$FFFFFFFF,d0
	beq	.failed
	move.l	d0,d5
	addq.l	#1,d5			; new generation
	; First save goes to A. Later saves use the opposite bank.
	moveq	#0,d4
	tst.l	d0
	beq.s	.needinit
	moveq	#1,d4
	tst.b	CTX+1.l
	beq.s	.build
	moveq	#0,d4
	bra.s	.build
.needinit:
	bsr	banks_dirty
	beq.s	.build
	jsr	read_combo.l
	bcc	.needconfirm
.build:
	bsr	build_record
	movea.l	#BANK_A,a2
	tst.w	d4
	beq.s	.erase
	movea.l	#BANK_B,a2
.erase:
	bsr	erase_bank
	tst.w	d0
	bne	.fail
	bsr	program_record
	tst.w	d0
	bne	.fail
	move.b	d4,CTX+1.l
	move.l	d5,CTX+2.l
	clr.w	CTX+6.l
	bra.s	.restore
.badsum:
	move.w	#$0007,CTX+6.l
	bra.s	.restore
.needconfirm:
	move.w	#$0005,CTX+6.l
	bra.s	.restore
.fail:
	; The commit may have landed even if the write reported an error.
	bsr	pick_latest
	cmp.l	d5,d0
	bne.s	.failed
	lea	SAVE_BUF.l,a1
	move.w	#SAVE_LEN-1,d2
.fcmp:
	cmpm.b	(a0)+,(a1)+
	bne.s	.failed
	dbra	d2,.fcmp
	move.b	CTX+1.l,d4
	move.l	d5,CTX+2.l
	clr.w	CTX+6.l
	bra.s	.restore
.failed:
	move.w	#$0002,CTX+6.l
	clr.b	CTX.l
.restore:
	bsr	resume
	move.w	(a7)+,sr
	movem.l	(a7)+,d0-d7/a0-a3
	rts

; Returns generation in d0 and payload pointer in a0. d0=0 if none.
pick_latest:
	moveq	#0,d0
	suba.l	a0,a0
	move.b	#$FF,CTX+1.l
	lea	BANK_A.l,a1
	bsr	parse_bank
	move.l	d1,d2
	movea.l	a2,a3
	lea	BANK_B.l,a1
	bsr	parse_bank
	cmp.l	d2,d1
	beq.s	.tie
	bhi.s	.bwin
	move.l	d2,d0
	movea.l	a3,a0
	clr.b	CTX+1.l
	rts
.bwin:
	move.l	d1,d0
	movea.l	a2,a0
	move.b	#1,CTX+1.l
	rts
.tie:
	tst.l	d1
	beq.s	.none
	; Equal generations: load bank A, and refuse further flash writes.
	move.l	d2,d0
	movea.l	a3,a0
	clr.b	CTX+1.l
	clr.b	CTX.l
	move.w	#$0003,CTX+6.l
	rts
.none:
	moveq	#0,d0
	rts

; a1 = bank. Returns generation in d1 and payload in a2. d1=0 if invalid.
parse_bank:
	moveq	#0,d1
	cmpi.w	#$0000,$B66(a1)
	bne.s	.bad
	cmpi.l	#$45544E47,(a1)
	bne.s	.bad
	cmpi.w	#1,4(a1)
	bne.s	.bad
	cmpi.w	#SAVE_LEN,6(a1)
	bne.s	.bad
	move.l	8(a1),d1
	beq.s	.bad
	cmpi.b	#$FF,$B65(a1)
	bne.s	.bad0
	lea	16(a1),a2
	bsr	crc_record
	cmp.l	12(a1),d3
	bne.s	.bad0
	move.l	a2,-(a7)
	movea.l	a2,a0
	bsr	game_check
	movea.l	(a7)+,a2
	tst.w	d0
	bne.s	.bad0
	rts
.bad0:
	moveq	#0,d1
.bad:
	rts

; CRC-32/ISO-HDLC of header bytes 0..11 followed by the payload. Result in d3.
crc_record:
	movem.l	d0-d2/a0,-(a7)
	moveq	#-1,d3
	movea.l	a1,a0
	move.w	#11,d2
	bsr	crc_bytes
	movea.l	a2,a0
	move.w	#SAVE_LEN-1,d2
	bsr	crc_bytes
	not.l	d3
	movem.l	(a7)+,d0-d2/a0
	rts

crc_bytes:
	moveq	#0,d0
	move.b	(a0)+,d0
	eor.b	d0,d3
	moveq	#7,d1
.bit:
	lsr.l	#1,d3
	bcc.s	.nox
	eori.l	#$EDB88320,d3
.nox:
	dbra	d1,.bit
	dbra	d2,crc_bytes
	rts

; a0 = 2901-byte payload. Returns d0=0 when the game checksum matches.
; The game sums the first 2899 bytes and stores the low byte, then the high byte.
game_check:
	movem.l	d1-d3/a0,-(a7)
	move.w	#2898,d2
	moveq	#0,d1
.sum:
	moveq	#0,d3
	move.b	(a0)+,d3
	add.w	d3,d1
	dbra	d2,.sum
	moveq	#0,d3
	move.b	1(a0),d3
	lsl.w	#8,d3
	move.b	(a0),d3
	cmp.w	d3,d1
	bne.s	.bad
	moveq	#0,d0
	bra.s	.out
.bad:
	moveq	#1,d0
.out:
	movem.l	(a7)+,d1-d3/a0
	rts

; Returns Z if both save banks are erased.
banks_dirty:
	lea	BANK_A.l,a0
	bsr	bank_dirty
	bne.s	.out
	lea	BANK_B.l,a0
	bsr	bank_dirty
.out:
	rts

bank_dirty:
	move.w	#($2000/2)-1,d1
.loop:
	cmpi.w	#$FFFF,(a0)+
	bne.s	.dirty
	dbra	d1,.loop
	moveq	#0,d0
	rts
.dirty:
	moveq	#1,d0
	rts

build_record:
	lea	HDR.l,a0
	move.l	#$45544E47,(a0)+
	move.w	#1,(a0)+
	move.w	#SAVE_LEN,(a0)+
	move.l	d5,(a0)+
	clr.l	(a0)+
	lea	HDR.l,a1
	lea	SAVE_BUF.l,a2
	bsr	crc_record
	move.l	d3,HDR+12.l
	rts

; Program one word from d1 to (a1), then advance a1.
; Returns d0=0 on success.
program_next:
	cmpi.w	#$FFFF,d1
	beq.s	.skip
	bsr	program_word
	tst.w	d0
	bne.s	.out
.skip:
	addq.w	#2,a1
	moveq	#0,d0
.out:
	rts

program_record:
	lea	HDR.l,a0
	movea.l	a2,a1
	moveq	#7,d7
.hdr:
	move.w	(a0)+,d1
	bsr	program_next
	tst.w	d0
	bne	.bad
	dbra	d7,.hdr
	lea	SAVE_BUF.l,a0
	move.w	#(SAVE_LEN/2)-1,d7
.pay:
	move.w	(a0)+,d1
	bsr	program_next
	tst.w	d0
	bne	.bad
	dbra	d7,.pay
	; Odd payload tail shares a word with the erased pad byte.
	moveq	#0,d1
	move.b	(a0),d1
	lsl.w	#8,d1
	ori.w	#$00FF,d1
	bsr	program_next
	tst.w	d0
	bne	.bad
	; Verify prefix and erased commit word.
	lea	HDR.l,a0
	movea.l	a2,a1
	moveq	#7,d7
.vhdr:
	cmpm.w	(a0)+,(a1)+
	bne	.bad
	dbra	d7,.vhdr
	lea	SAVE_BUF.l,a0
	move.w	#(SAVE_LEN/2)-1,d7
.vpay:
	cmpm.w	(a0)+,(a1)+
	bne	.bad
	dbra	d7,.vpay
	moveq	#0,d1
	move.b	(a0),d1
	lsl.w	#8,d1
	ori.w	#$00FF,d1
	cmp.w	(a1),d1
	bne	.bad
	cmpi.w	#$FFFF,$B66(a2)
	bne	.bad
	move.w	#$0000,d1
	lea	$B66(a2),a1
	bsr	program_word
	tst.w	d0
	bne.s	.bad
	movea.l	a2,a1
	bsr	parse_bank
	tst.l	d1
	beq.s	.bad
	cmp.l	d5,d1
	bne.s	.bad
	moveq	#0,d0
	rts
.bad:
	moveq	#1,d0
	rts

; a1 = destination, d1 = word. Returns d0=0 on success.
program_word:
	cmpi.w	#$FFFF,(a1)
	bne.s	.bad
	bsr	save_sentinels
	bsr	unlock
	move.w	#$00A0,U1.l
	move.w	d1,(a1)
	bsr	wait_ready
	tst.w	d0
	bne.s	.bad
	cmp.w	(a1),d1
	bne.s	.bad
	moveq	#0,d0
	rts
.bad:
	moveq	#1,d0
	rts

erase_bank:
	bsr	save_sentinels
	bsr	unlock
	move.w	#$0080,U1.l
	bsr	unlock
	move.w	#$0030,(a2)
	movea.l	a2,a1
	bsr	wait_ready
	tst.w	d0
	bne.s	.bad
	movea.l	a2,a1
	move.w	#($2000/2)-1,d1
.blank:
	cmpi.w	#$FFFF,(a1)+
	bne.s	.bad
	dbra	d1,.blank
	moveq	#0,d0
	rts
.bad:
	moveq	#1,d0
	rts

unlock:
	move.w	#$00AA,U1.l
	move.w	#$0055,U2.l
	rts

; Capture two ROM words outside the save sectors while the array is readable.
save_sentinels:
	move.w	$00000004.l,CTX+24.l
	move.w	$00008000.l,CTX+26.l
	rts

; a1 = status address. DQ6 toggle, DQ5 fail.
; The primary deadline covers a slow sector erase. A timeout latches result 6,
; paints the fault mark, and writes reset. Reset clears a stuck command or
; status mode. It does not stop a sector erase that is still running, so this
; RAM copy keeps polling until DQ6 is stable and the saved array sentinels
; read back. Only then does it return. The caller still sees a failed
; transaction, and it never resumes while those sentinels are wrong.
wait_ready:
	movem.l	d4-d5,-(a7)
	move.l	#$00200000,d6
	moveq	#0,d5
.loop:
	move.w	(a1),d2
	move.w	(a1),d3
	move.w	d2,d4
	eor.w	d3,d4
	andi.w	#$0040,d4
	beq.s	.stable
	btst	#5,d3
	beq.s	.more
	move.w	(a1),d2
	move.w	(a1),d3
	move.w	d2,d4
	eor.w	d3,d4
	andi.w	#$0040,d4
	beq.s	.stable
	moveq	#1,d5
	move.w	#$00F0,RESET_CMD.l
	move.l	#$00020000,d6
	bra.s	.loop
.more:
	tst.w	d5
	bne.s	.grace
	subq.l	#1,d6
	bne.s	.loop
	moveq	#1,d5
	move.w	#$0006,CTX+6.l
	bsr	fault_notice
	move.w	#$00F0,RESET_CMD.l
	move.l	#$00200000,d6
	bra.s	.loop
.grace:
	subq.l	#1,d6
	bne.s	.loop
	bsr	fault_notice
	move.l	#$00200000,d6
	bra.s	.loop
.stable:
	tst.w	d5
	beq.s	.ok
	move.w	CTX+26.l,d4
	cmp.w	$00008000.l,d4
	bne.s	.hold
	move.w	CTX+24.l,d4
	cmp.w	$00000004.l,d4
	bne.s	.hold
	bra.s	.bad
.hold:
	bsr	fault_notice
	move.l	#$00200000,d6
	bra	.loop
.ok:
	movem.l	(a7)+,d4-d5
	moveq	#0,d0
	rts
.bad:
	movem.l	(a7)+,d4-d5
	moveq	#1,d0
	rts

quiesce:
	move.w	#$0100,$A11100.l
.z80:
	btst	#0,$A11100.l
	bne.s	.z80
	lea	$C00004.l,a0
.dma:
	move.w	(a0),d0
	btst	#1,d0
	bne.s	.dma
	rts

resume:
	move.w	#0,$A11100.l
	rts

; Flash may be busy, so this path cannot fetch from ROM.
fault_notice:
	lea	$C00004.l,a0
	move.w	#$8700,(a0)
	move.l	#$40000003,(a0)
	move.w	#$0001,$C00000.l
	rts

ram_end:

; Hold Fire + 1 Player + 2 Players to keep this screen up.
; Raw ports are active low: Fire is TH=1 bit 4, 1P/2P are TH=0 bits 5 and 4.
flash_diag:
	bsr	read_combo
	bcc.s	.out
	move.w	CTX+10.l,d1
	moveq	#2,d0
	bsr	draw_word
	move.w	CTX+20.l,d1
	moveq	#8,d0
	bsr	draw_word
	moveq	#0,d1
	move.b	CTX+22.l,d1
	moveq	#14,d0
	bsr	draw_byte
	moveq	#0,d1
	move.b	CTX+23.l,d1
	moveq	#17,d0
	bsr	draw_byte
	moveq	#0,d1
	move.b	CTX+1.l,d1
	moveq	#20,d0
	bsr	draw_byte
	move.w	CTX+4.l,d1
	moveq	#24,d0
	bsr	draw_word
	move.w	CTX+6.l,d1
	moveq	#30,d0
	bsr	draw_word
.wait:
	bsr	read_combo
	bcs.s	.wait
.out:
	rts

read_combo:
	lea	$A10003.l,a0
	move.b	#$40,(a0)
	nop
	nop
	move.b	(a0),d0
	btst	#4,d0
	bne.s	.no
	move.b	#$00,(a0)
	nop
	nop
	move.b	(a0),d0
	andi.b	#$30,d0
	bne.s	.no
	ori	#1,ccr
	rts
.no:
	andi	#$FE,ccr
	rts

; d0 = column, d1 = word
draw_word:
	move.w	d1,-(a7)
	lsr.w	#8,d1
	bsr	draw_byte
	move.w	(a7)+,d1
	addq.w	#2,d0
	bsr	draw_byte
	rts

draw_byte:
	move.w	d1,-(a7)
	lsr.b	#4,d1
	bsr	draw_nib
	move.w	(a7)+,d1
	addq.w	#1,d0
	bsr	draw_nib
	rts

draw_nib:
	movem.l	d0-d1,-(a7)
	andi.w	#$3F,d0
	add.w	d0,d0
	addi.w	#2*64*4,d0		; row 4
	ori.w	#$4000,d0
	swap	d0
	move.w	#$0003,d0
	move.l	d0,$C00004.l
	andi.w	#$000F,d1
	addq.w	#1,d1
	move.w	d1,$C00000.l
	movem.l	(a7)+,d0-d1
	rts

; Draw the last result and leave it up briefly. Flash is readable again here.
session_notice:
	move.w	CTX+6.l,d1
	moveq	#2,d0
	bsr	draw_word
	move.l	#$00040000,d2
.wait:
	subq.l	#1,d2
	bne.s	.wait
	rts

flash_end:
