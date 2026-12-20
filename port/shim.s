; RedKid boot shim for Star Trek on the Galaga Micro Player Pro.
; Assembled at SHIM_BASE. pad_read is exported for the Star Trek pad-reader hook.

SHIM_BASE	equ	$0F4946

	org	SHIM_BASE

shim_entry:
	move.w	#$2700,sr
	move.l	#$00FF0180,a7

	; RedKid latch unlock, matching the Galaga boot path.
	move.w	#$0055,$000000.l
	move.w	#$00AA,$000000.l
	move.w	#$000E,$000000.l
	move.w	#$FF07,$B01008.l
	ori.w	#$0040,$B00010.l

	; TMSS
	move.b	$A10001.l,d0
	andi.b	#$0F,d0
	beq.s	.no_tmss
	move.l	#$53454741,$A14000.l
.no_tmss:

	; Audio clocks and game-launch LCD values from Galaga 0x004472 / 0x004240.
	move.w	#$0077,$B00018.l
	move.w	#$2620,$B01054.l
	move.w	$B00010.l,d0
	ori.w	#$02F7,d0
	move.w	d0,$B00010.l
	move.w	#$0000,$B00000.l
	move.w	#$0400,$B01000.l
	move.w	#$0002,$B01002.l
	move.w	#$0001,$B01036.l
	move.w	#$0004,$B0001A.l
	move.w	#$0008,$B00012.l
	move.w	#$FF07,$B01008.l
	move.w	#$001C,$B01018.l
	move.w	#$0033,$B01014.l
	move.w	#$0122,$B0101A.l
	move.w	#$0000,$B01022.l
	move.w	#$0000,$B01006.l
	move.w	$B01000.l,d0
	ori.w	#$00A0,d0
	move.w	d0,$B01000.l
	move.w	#$0003,$B01004.l
	move.w	$B01000.l,d0
	andi.w	#$FF7F,d0
	move.w	d0,$B01000.l
	move.w	$B01000.l,d0
	ori.w	#$0020,d0
	move.w	d0,$B01000.l

	jsr	pad_init
	bsr	diag_show

	; Star Trek performs its own Genesis boot from the original reset PC.
	move.l	#$00FF0180,a7
	jmp	$00002B66.l

; ---------------------------------------------------------------------------
; Pad diagnostic: show raw TH=1 / TH=0 bytes for $A10003 and $A10005.
; Start, or any newly pressed face button after the readout is up, continues.
; ---------------------------------------------------------------------------
diag_show:
	bsr	vdp_diag_init

.loop:
	jsr	read_raw_ports
	bsr	draw_raw_bytes

	; Continue on Start from either port (TH=0, bit 5 active low).
	move.b	$FF9C31.l,d0
	and.b	$FF9C33.l,d0
	btst	#5,d0
	beq	.done

	; Also continue on a pressed A/B so the test cannot stick
	; if Credit is not wired as Start.
	move.b	$FF9C31.l,d0
	and.b	$FF9C33.l,d0
	andi.b	#$30,d0
	cmpi.b	#$30,d0
	bne	.done

	move.w	#$0800,d0
.delay:
	dbra	d0,.delay
	bra	.loop
.done:
	rts

vdp_diag_init:
	lea	$C00004.l,a0
	move.w	#$8004,(a0)
	move.w	#$8174,(a0)
	move.w	#$8230,(a0)
	move.w	#$8407,(a0)
	move.w	#$8700,(a0)
	move.w	#$8C81,(a0)
	move.w	#$9001,(a0)
	move.w	#$9100,(a0)
	move.w	#$9200,(a0)

	; Palette 0 black, palette 1 white.
	move.l	#$C0000000,(a0)
	lea	$C00000.l,a1
	move.w	#$0000,(a1)
	move.w	#$0EEE,(a1)

	; Clear tile 0 and upload hex font at tile 1.
	move.l	#$40000000,(a0)
	moveq	#7,d1
.clr:
	move.l	#0,(a1)
	dbra	d1,.clr

	lea	hex_font,a2
	moveq	#15,d2
.glyph:
	moveq	#7,d3
.row:
	moveq	#0,d0
	move.b	(a2)+,d0
	moveq	#0,d4
	moveq	#7,d5
.bit:
	lsl.l	#4,d4
	btst	d5,d0
	beq.s	.nobit
	ori.b	#1,d4
.nobit:
	dbra	d5,.bit
	move.l	d4,(a1)
	dbra	d3,.row
	dbra	d2,.glyph

	; Clear plane A.
	move.l	#$40000003,(a0)
	move.w	#($1000/2)-1,d1
.plane:
	move.w	#0,(a1)
	dbra	d1,.plane
	rts

draw_raw_bytes:
	; Show P1 hi/lo and P2 hi/lo as four hex bytes on row 2.
	lea	$FF9C30.l,a3
	move.w	#2,d6			; column
	moveq	#3,d7
.each:
	moveq	#0,d1
	move.b	(a3)+,d1
	move.w	d6,d0
	bsr	draw_hex_at
	addq.w	#3,d6
	dbra	d7,.each
	rts

; d0 = column, d1 = byte
draw_hex_at:
	movem.l	d0-d2,-(a7)
	move.w	d1,d2
	lsr.b	#4,d1
	bsr	poke_tile
	addq.w	#1,d0
	move.w	d2,d1
	andi.b	#$0F,d1
	bsr	poke_tile
	movem.l	(a7)+,d0-d2
	rts

; d0 = column, d1 = nibble 0-15, drawn on row 2
poke_tile:
	movem.l	d0-d1,-(a7)
	andi.w	#$3F,d0
	add.w	d0,d0
	addi.w	#2*64*2,d0		; row 2
	ori.w	#$4000,d0
	swap	d0
	clr.w	d0
	move.l	d0,$C00004.l
	addq.w	#1,d1			; tile 0 blank, font starts at 1
	move.w	d1,$C00000.l
	movem.l	(a7)+,d0-d1
	rts

boot_end:

; Pad reader, raw capture, and hex font live in the second unused hole.
	org	$0F56D4

; ---------------------------------------------------------------------------
; Raw port capture. Bytes are the active-low values read from the pad ports.
; Stored in work RAM because the shim itself lives in flash.
; ---------------------------------------------------------------------------
read_raw_ports:
	lea	$A10003.l,a0
	move.b	#$40,(a0)
	nop
	nop
	move.b	(a0),$FF9C30.l
	move.b	#$00,(a0)
	nop
	nop
	move.b	(a0),$FF9C31.l

	lea	$A10005.l,a0
	move.b	#$40,(a0)
	nop
	nop
	move.b	(a0),$FF9C32.l
	move.b	#$00,(a0)
	nop
	nop
	move.b	(a0),$FF9C33.l
	move.b	#$40,(a0)
	rts

pad_init:
	move.b	#$40,$A10009.l
	move.b	#$40,$A1000B.l
	move.b	#$40,$A10003.l
	move.b	#$40,$A10005.l
	rts


; ---------------------------------------------------------------------------
; Replacement Star Trek pad reader.
; Same entry convention as 0x01001E: d2 = pad index 0 or 1.
; Player 1 merges the provisional cabinet map and pad-2 buttons.
; ---------------------------------------------------------------------------
	even
pad_read:
	movem.l	d0-d3/a0/a2-a5,-(a7)
	andi.l	#1,d2
	move.w	d2,d3
	add.w	d3,d3

	move.w	#$0100,$A11100.l
.z80:
	btst	#0,$A11100.l
	bne.s	.z80

	move.w	d2,d0
	bsr	read_mask
	tst.w	d2
	bne.s	.have_mask

	; Provisional map, pending the diagnostic:
	; joystick = pad 1 d-pad
	; Fire assumed pad-1 B -> A
	; 2 Players assumed pad-2 B -> B
	; 1 Player assumed pad-2 C -> C
	; Credit assumed Start on either port
	; Native pad-1 A/C/Start and pad-2 A/Start are also kept.
	move.b	d0,d1			; pad 1 mask
	move.w	#1,d0
	bsr	read_mask		; pad 2 mask in d0
	move.b	d0,d2			; pad 2

	move.b	d1,d0
	andi.b	#$0F,d0			; d-pad

	btst	#6,d1			; pad1 A
	beq.s	.no_a1
	ori.b	#$40,d0
.no_a1:
	btst	#4,d1			; Fire / pad1 B -> A
	beq.s	.no_fire
	ori.b	#$40,d0
.no_fire:
	btst	#6,d2			; pad2 A -> A
	beq.s	.no_a2
	ori.b	#$40,d0
.no_a2:
	btst	#4,d2			; 2P / pad2 B -> B
	beq.s	.no_b
	ori.b	#$10,d0
.no_b:
	btst	#5,d1			; pad1 C
	beq.s	.no_c1
	ori.b	#$20,d0
.no_c1:
	btst	#5,d2			; 1P / pad2 C -> C
	beq.s	.no_c2
	ori.b	#$20,d0
.no_c2:
	btst	#7,d1
	bne.s	.start
	btst	#7,d2
	beq.s	.have_mask
.start:
	ori.b	#$80,d0

.have_mask:
	move.w	#0,$A11100.l

	lea	$FF0F26.l,a0
	lea	$FF0F2A.l,a3
	lea	$FF0F32.l,a4
	lea	$FF0F2E.l,a5
	adda.w	d3,a0
	adda.w	d3,a3
	adda.w	d3,a4
	adda.w	d3,a5

	move.b	(a0),d2
	move.b	d2,(a3)
	move.b	d0,(a0)
	eor.b	d0,d2
	move.b	d2,(a5)
	not.b	d2
	and.b	d0,d2
	beq.s	.no_hold
	addq.b	#1,(a4)
	bra.s	.done_hold
.no_hold:
	move.b	#0,(a4)
.done_hold:
	movem.l	(a7)+,d0-d3/a0/a2-a5
	rts

; d0 = pad index 0/1. Returns pressed mask in d0.b
read_mask:
	movem.l	d1-d2/a0,-(a7)
	lea	$A10003.l,a0
	tst.w	d0
	beq.s	.p1
	lea	$A10005.l,a0
.p1:
	move.b	#$00,(a0)
	nop
	nop
	move.b	(a0),d1
	move.b	#$40,(a0)
	nop
	nop
	move.b	(a0),d2
	andi.b	#$3F,d2
	andi.b	#$30,d1
	lsl.b	#2,d1
	or.b	d2,d1
	not.b	d1
	move.b	d1,d0
	movem.l	(a7)+,d1-d2/a0
	rts

	even
hex_font:
	dc.b	$3C,$66,$6E,$76,$66,$66,$3C,$00	; 0
	dc.b	$18,$38,$18,$18,$18,$18,$7E,$00	; 1
	dc.b	$3C,$66,$06,$0C,$18,$30,$7E,$00	; 2
	dc.b	$3C,$66,$06,$1C,$06,$66,$3C,$00	; 3
	dc.b	$0C,$1C,$3C,$6C,$7E,$0C,$0C,$00	; 4
	dc.b	$7E,$60,$7C,$06,$06,$66,$3C,$00	; 5
	dc.b	$1C,$30,$60,$7C,$66,$66,$3C,$00	; 6
	dc.b	$7E,$06,$0C,$18,$30,$30,$30,$00	; 7
	dc.b	$3C,$66,$66,$3C,$66,$66,$3C,$00	; 8
	dc.b	$3C,$66,$66,$3E,$06,$0C,$38,$00	; 9
	dc.b	$18,$3C,$66,$66,$7E,$66,$66,$00	; A
	dc.b	$7C,$66,$66,$7C,$66,$66,$7C,$00	; B
	dc.b	$3C,$66,$60,$60,$60,$66,$3C,$00	; C
	dc.b	$78,$6C,$66,$66,$66,$6C,$78,$00	; D
	dc.b	$7E,$60,$60,$7C,$60,$60,$7E,$00	; E
	dc.b	$7E,$60,$60,$7C,$60,$60,$60,$00	; F

shim_end:
