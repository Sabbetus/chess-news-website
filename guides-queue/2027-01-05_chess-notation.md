---
title: "How to Read Chess Notation"
searchTitle: "How to Read Chess Notation: Moves and Symbols Explained"
publishDate: "2027-01-05"
sourceName: "FIDE Laws of Chess, Appendix C"
sourceUrl: "https://handbook.fide.com/chapter/E012023"
continent: "global"
selectionScore: 0
reviewStatus: "published"
metaDescription: "How to read chess moves such as Nf3, exd5 and O-O, what !!, ?! and +1.5 mean, and a famous short game to practise on."
socialCopy: "Nf3, exd5, O-O-O, 17.Rd8#. Chess notation looks like code, but you can learn to read it in ten minutes."
image:
  src: "./_images/Sriram_Jha_19th_Bangkok_Chess_Club_Open.webp"
  credit: "Aryan Sriram, CC0, via Wikimedia Commons"
  sourceUrl: "https://commons.wikimedia.org/wiki/File%3ASriram_Jha_19th_Bangkok_Chess_Club_Open.jpg"
  caption: "Sriram Jha writing down a move at the Bangkok Chess Club Open"
gamePgn: "chess-notation.pgn"
gameCaption: "Paul Morphy vs the Duke of Brunswick and Count Isouard, Paris 1858"
---

<div class="short-answer">

**The short answer**

A move is a piece letter plus the square it goes to. Nf3 means a knight goes to f3. Pawns have no letter, so e4 means a pawn goes to e4.

An x is a capture, + is check, # is checkmate, and O-O is castling kingside. Signs such as ! and ? are somebody's opinion of the move, and a number like +1.5 is a computer's view of who is better.

</div>


Every serious game is written down in the same system, called algebraic notation. Once you can read it, you can play through any game from the last few centuries, including the ones in our articles.

## The squares

Every square has a name. The columns, called files, go from a to h, starting on White's left. The rows, called ranks, go from 1 to 8, starting on White's side.

White's king begins on e1 and Black's on e8.

## The pieces

| Letter | Piece |
|:---|:---|
| K | King |
| Q | Queen |
| R | Rook |
| B | Bishop |
| N | Knight (K was taken) |
| no letter | Pawn |

Other languages use their own letters, so a German book has S for the knight (Springer). That's why many books print small pictures of the pieces instead.

## Reading a move

| You see | It means |
|:---|:---|
| e4 | A pawn goes to e4 |
| Nf3 | A knight goes to f3 |
| Bxf3 | A bishop captures on f3 |
| dxe5 | The pawn on the d-file captures on e5 |
| Nbd7 | The knight on the b-file goes to d7, because another knight could go there too |
| O-O | Castling kingside |
| O-O-O | Castling queenside |
| e8=Q | A pawn reaches e8 and becomes a queen |
| Bxb5+ | A bishop captures on b5 and gives check |
| Rd8# | A rook goes to d8 and it's checkmate |

Moves are numbered in pairs. "1.e4 e5" is White's first move and Black's reply. Three dots mean that only Black's move is shown, so "11...Nbd7" is Black's 11th move.

## What !! and ?! mean

These marks aren't part of the move. An author or a website adds them afterwards to judge it.

| Sign | Meaning |
|:---|:---|
| !! | Brilliant |
| ! | Good move |
| !? | Interesting, worth a try |
| ?! | Doubtful |
| ? | Mistake |
| ?? | Blunder |

At the end you'll see the result: 1-0 if White won, 0-1 if Black won and ½-½ for a draw.

## What +1.5 means

On a live broadcast or in a computer analysis you'll also see numbers, often with a bar beside the board that is part white and part black. They're a chess engine's opinion of who is better, counted in pawns:

| Number | Roughly means |
|:---|:---|
| 0.0 | Equal |
| +0.5 | White is slightly better |
| +1.5 | White has a clear advantage |
| +3 or more | White should win |
| −3 or less | Black should win |
| M5 | Checkmate in five moves with best play |

The engine assumes perfect play from both sides. A position can be 0.0 and still be much harder to play for one side, so a jump in the number doesn't always mean the players noticed anything.

## Try it on a real game

The board on this page shows one of the most famous short games ever played. Paul Morphy had White against two noblemen in a box at the Paris opera in 1858. Click a move to see it on the board:

- [3...Bg4](#ply-6): a bishop goes to g4 and pins the knight.
- [4.dxe5](#ply-7): White's d-pawn captures on e5.
- [10.Nxb5](#ply-19): Morphy gives up a knight to open lines.
- [11...Nbd7](#ply-22): two knights could reach d7, so the b tells you which one.
- [12.O-O-O](#ply-23): White castles queenside, and the rook lands on the open d-file.
- [16.Qb8+](#ply-31): a queen sacrifice, with check.
- [17.Rd8#](#ply-33): checkmate.

## Common questions

**Do I have to write down my moves?** In long tournament games, yes. In rapid and blitz you don't; our guide to [tournament rules](/articles/over-the-board-rules/) has the details.

**What does "e.p." mean?** En passant, the special pawn capture. It's optional, so you may just see the capture itself, such as exd6.

**What are PGN files?** Plain text files with a game in this notation. Every chess program and website can open them.
