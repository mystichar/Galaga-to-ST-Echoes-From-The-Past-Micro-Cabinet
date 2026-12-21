; Cabinet pause art for Echoes from the Past.
; Replaces the stock Genesis controller picture. Label text, positions,
; and the pause font stay on the original ROM path.
;
; The pause VRAM save is expanded by $C20 bytes so tiles $7000-$9ABF can be
; restored. Scratch therefore starts at $FF1370+$3A00. Tiles are decoded
; through a 4.5 KB window in that scratch area and DMA'd to VRAM in chunks.

	org	$1883F6

pause_blob:
tile_size:
	dc.w	10912
tile_lz:
	incbin	"pause_tiles.lz"
	even
map_size:
	dc.w	1620
map_lz:
	incbin	"pause_map.lz"
	even
pause_palette:
	incbin	"pause_palette.bin"
black_tile:
	dcb.b	32,$44

SCRATCH		equ	$3A00
BUF_CAP		equ	4608
BUF_KEEP	equ	4096
BUF_FLUSH	equ	512

; a0 = compressed source, a1 = destination, d0 = output byte count.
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
	addq.w	#3,d3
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

; d0 = byte to store. Index 0 is transparent, so background pixels become
; opaque black index 4 before they enter the LZSS window.
emit_tile_byte:
	move.w	d1,-(a7)
	move.b	d0,d1
	andi.b	#$F0,d1
	bne.s	.low
	ori.b	#$40,d0
.low:
	move.b	d0,d1
	andi.b	#$0F,d1
	bne.s	.store
	ori.b	#$04,d0
.store:
	move.b	d0,(a3)+
	addq.w	#1,d6
	move.w	(a7)+,d1
	cmpi.w	#BUF_CAP,d6
	bne.s	.done
	bsr	flush_tile_window
.done:
	rts

flush_tile_window:
	movem.l	d0-d1/a0-a1,-(a7)
	movea.l	a2,a0
	movea.l	a5,a1
	move.w	#BUF_FLUSH/2,d0
	moveq	#2,d1
	jsr	$FB04.l
	jsr	$11F20.l
	jsr	$FB46.l
	adda.w	#BUF_FLUSH,a5
	movea.l	a2,a0
	adda.w	#BUF_FLUSH,a0
	movea.l	a2,a1
	move.w	#BUF_KEEP-1,d0
.slide:
	move.b	(a0)+,(a1)+
	dbra	d0,.slide
	movea.l	a2,a3
	adda.w	#BUF_KEEP,a3
	suba.w	#BUF_FLUSH,a4
	move.w	#BUF_KEEP,d6
	movem.l	(a7)+,d0-d1/a0-a1
	rts

flush_tile_tail:
	tst.w	d6
	beq.s	.done
	movem.l	d0-d1/a0-a1,-(a7)
	movea.l	a2,a0
	movea.l	a5,a1
	move.w	d6,d0
	lsr.w	#1,d0
	moveq	#2,d1
	jsr	$FB04.l
	jsr	$11F20.l
	jsr	$FB46.l
	movem.l	(a7)+,d0-d1/a0-a1
.done:
	rts

; Decode pause tiles into the scratch window and DMA them to VRAM $7000.
decode_pause_tiles:
	movem.l	d1-d7/a2-a6,-(a7)
	lea	tile_lz.l,a0
	movea.l	$FF1370.l,a2
	adda.w	#SCRATCH,a2
	movea.l	a2,a3
	lea	$7000.l,a5
	moveq	#0,d6
	move.w	#10912,d7
.block:
	tst.w	d7
	beq	.done
	moveq	#0,d5
	move.b	(a0)+,d5
	moveq	#0,d4
.item:
	tst.w	d7
	beq	.done
	btst	d4,d5
	beq.s	.match
	move.b	(a0)+,d0
	bsr	emit_tile_byte
	subq.w	#1,d7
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
	addq.w	#3,d3
	movea.l	a3,a4
	suba.w	d1,a4
	subq.w	#1,d3
.copy:
	move.b	(a4)+,d0
	bsr	emit_tile_byte
	subq.w	#1,d7
	dbra	d3,.copy
.next:
	addq.w	#1,d4
	cmpi.w	#8,d4
	bne.s	.item
	bra.s	.block
.done:
	bsr	flush_tile_tail
	movem.l	(a7)+,d1-d7/a2-a6
	rts

load_pause_tiles:
	movem.l	d0-d2/a0-a2,-(a7)
	bsr	decode_pause_tiles
	lea	black_tile.l,a0
	lea	$9AA0.l,a1
	moveq	#16,d0
	moveq	#2,d1
	jsr	$FB04.l
	jsr	$11F20.l
	jsr	$FB46.l
	movem.l	(a7)+,d0-d2/a0-a2
	rts

load_pause_map:
	movem.l	d0-d3/a0-a2,-(a7)
	lea	map_lz.l,a0
	moveq	#0,d0
	move.w	map_size.l,d0
	movea.l	$FF1370.l,a1
	adda.w	#SCRATCH,a1
	movea.l	a1,a2
	bsr	lzss_decompress

	; Convert 30x27 tile ids into nametable words.
	; Priority set, palette line 0, tile base $380.
	movea.l	a2,a0
	move.w	#809,d3
.conv:
	move.w	(a0),d0
	addi.w	#$8380,d0
	move.w	d0,(a0)+
	dbra	d3,.conv

	; Opaque black underlay for the cells around the 30x27 picture.
	movea.l	$FF136C.l,a1
	move.w	#$037F,d2
	move.w	#$84D5,d0
	jsr	$11FE2.l

	movea.l	a2,a0
	movea.l	$FF136C.l,a1
	adda.w	#$0042,a1
	moveq	#26,d7
.row:
	move.w	#30,d0
	moveq	#2,d1
	jsr	$FB04.l
	jsr	$11F20.l
	jsr	$FB46.l
	adda.w	#60,a0
	adda.w	#64,a1
	dbra	d7,.row
	movem.l	(a7)+,d0-d3/a0-a2
	rts

load_pause_palette:
	movem.l	d0-d2/a0-a2,-(a7)
	lea	$338A0.l,a0
	moveq	#0,d0
	moveq	#$40,d1
	jsr	$101C2.l
	lea	pause_palette.l,a0
	lea	$FF1236.l,a1
	moveq	#15,d1
.pal:
	move.w	(a0)+,(a1)+
	dbra	d1,.pal
	move.w	#$0000,$FF123E.l

	; Commit the target palette immediately. The pause fade was leaving
	; CRAM on the gameplay colours.
	lea	$FF1236.l,a0
	lea	$FF12B6.l,a1
	lea	$FF11B6.l,a2
	moveq	#63,d1
.commit:
	move.w	(a0),(a1)+
	move.w	(a0)+,(a2)+
	dbra	d1,.commit
	move.w	#$0010,$FF1336.l

	lea	$C00004.l,a1
	move.w	#$8F02,(a1)
	move.l	#$C0000000,(a1)
	lea	$C00000.l,a1
	lea	$FF12B6.l,a0
	moveq	#63,d1
.cram:
	move.w	(a0)+,(a1)
	dbra	d1,.cram
	move.w	#$8700,$C00004.l
	movem.l	(a7)+,d0-d2/a0-a2
	rts

pause_blob_end:
