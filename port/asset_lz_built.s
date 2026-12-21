ASSET_BASE	equ	$14FEA2
PLANE_SCRATCH	equ	$FFB000
PLANE_BACKUP	equ	$FFD000
PLANE_BACKUP_SAVE	equ	$FFF000
PLANE_BYTES	equ	$2000
; Dispatcher for recompressed Star Trek streams.
; C02A flag: high byte of the 4-byte length is $80, length stays in the low 24 bits.
; C3F4 flag: length word bit 15. Bit 0 selects plane-split LZSS.
; Unflagged streams replay the original prologue and resume the stock decoder.
;
; LZSS matches the pause decoder, except length code 15 reads one extra byte
; and the match length is 18 + that byte.

	org	ASSET_BASE

c02a_dispatch:
	tst.b	(a0)
	bmi.s	.flagged
	movem.l	d0-d7/a0-a6,-(a7)
	movea.l	a0,a2
	jmp	$00C030.l
.flagged:
	movem.l	d0-d7/a0-a6,-(a7)
	move.l	(a0)+,d0
	andi.l	#$00FFFFFF,d0
	bsr	lzss_decompress
	movem.l	(a7)+,d0-d7/a0-a6
	rts

c3f4_dispatch:
	move.w	(a0),d0
	bmi.s	.flagged
	movem.l	d2-d6/a0-a2,-(a7)
	movea.l	a1,a2
	jmp	$00C3FA.l
.flagged:
	movem.l	d2-d6/a0-a2,-(a7)
	move.w	(a0)+,d5
	move.w	d5,d6
	andi.w	#$7FFE,d6
	lsr.w	#1,d6			; bytes per plane
	btst	#0,d5
	bne.s	.planes
	moveq	#0,d0
	move.w	d6,d0
	add.w	d0,d0
	bsr	lzss_decompress
	bra.s	.done
.planes:
	; Both planes decode into the caller's RAM destination, then interleave
	; in place. No work-RAM scratch window is borrowed.
	move.l	a4,-(a7)
	movea.l	a1,a4
	moveq	#0,d0
	move.w	d6,d0
	bsr	lzss_decompress
	movea.l	a4,a1
	adda.w	d6,a1
	moveq	#0,d0
	move.w	d6,d0
	bsr	lzss_decompress
	movea.l	a4,a1
	bsr	interleave_planes
	movea.l	(a7)+,a4
.done:
	movem.l	(a7)+,d2-d6/a0-a2
	rts

; a1 = destination, d6 = bytes per plane. Even plane is in the first half,
; odd plane in the second. Visited bits live at $FFF600, unused during decode.
interleave_planes:
	movem.l	d0-d5/a0-a2,-(a7)
	lea	$00FFF600.l,a2
	move.w	d6,d0
	add.w	d0,d0			; output bytes
	move.w	d0,d5
	addq.w	#7,d0
	lsr.w	#3,d0
	subq.w	#1,d0
	bmi.s	.cleared
.clr:
	clr.b	(a2)+
	dbra	d0,.clr
.cleared:
	lea	$00FFF600.l,a2
	moveq	#0,d4			; start index
.scan:
	cmp.w	d5,d4
	bhs	.done
	move.w	d4,d0
	bsr	bit_test
	bne.s	.next
	move.w	d4,d1			; cycle cursor
	move.b	(a1,d4.w),d2		; carry
.cycle:
	move.w	d1,d0
	bsr	bit_set
	move.w	d1,d3
	cmp.w	d6,d3
	bhs.s	.odd
	add.w	d3,d3			; even byte -> 2*i
	bra.s	.have
.odd:
	sub.w	d6,d3
	add.w	d3,d3
	addq.w	#1,d3			; odd byte -> 2*i+1
.have:
	cmp.w	d4,d3
	beq.s	.close
	move.b	(a1,d3.w),d0
	move.b	d2,(a1,d3.w)
	move.b	d0,d2
	move.w	d3,d1
	bra.s	.cycle
.close:
	move.b	d2,(a1,d4.w)
.next:
	addq.w	#1,d4
	bra.s	.scan
.done:
	movem.l	(a7)+,d0-d5/a0-a2
	rts

; d0 = bit index, a2 = bitset. Returns Z clear if already set.
bit_test:
	move.w	d0,d3
	lsr.w	#3,d3
	move.b	(a2,d3.w),d3
	andi.w	#7,d0
	btst	d0,d3
	rts

bit_set:
	movem.l	d0-d1,-(a7)
	move.w	d0,d1
	lsr.w	#3,d1
	andi.w	#7,d0
	bset	d0,(a2,d1.w)
	movem.l	(a7)+,d0-d1
	rts

; a0 = compressed source, a1 = destination, d0 = output byte count.
; Returns with a0 advanced to the next stream byte.
lzss_decompress:
	movem.l	d1-d5/a2-a3,-(a7)
	movea.l	a1,a2
	adda.l	d0,a2
.block:
	cmpa.l	a2,a1
	bhs	.done
	moveq	#0,d5
	move.b	(a0)+,d5
	moveq	#0,d4
.item:
	cmpa.l	a2,a1
	bhs	.done
	btst	d4,d5
	beq.s	.match
	move.b	(a0)+,(a1)+
	bra.s	.next
.match:
	moveq	#0,d1
	move.b	(a0)+,d1
	lsl.w	#4,d1
	moveq	#0,d2
	move.b	(a0)+,d2
	move.w	d2,d3
	lsr.w	#4,d2
	or.w	d2,d1
	addq.w	#1,d1
	andi.w	#$000F,d3
	cmpi.w	#15,d3
	bne.s	.short
	moveq	#0,d3
	move.b	(a0)+,d3
	addi.w	#18,d3
	bra.s	.gotlen
.short:
	addq.w	#3,d3
.gotlen:
	movea.l	a1,a3
	suba.w	d1,a3
	subq.w	#1,d3
.copy:
	move.b	(a3)+,(a1)+
	dbra	d3,.copy
.next:
	addq.w	#1,d4
	cmpi.w	#8,d4
	bne.s	.item
	bra.s	.block
.done:
	movem.l	(a7)+,d1-d5/a2-a3
	rts

asset_lz_end:
