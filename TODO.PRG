* ============================================================
* TODO.PRG - TUI todo manager for MiniClip
*
* Run:  python miniclip.py TODO.PRG
*       (needs a real terminal; do NOT pass --no-tui)
*
* Keys:
*   Up/Down   move selection
*   A         add item
*   E         edit selected item
*   D         delete selected item
*   Space     toggle done/not done
*   Q         quit
*
* Items persist in TODO.TXT next to the program
* (one line per item: done-marker + text).
* ============================================================

STATIC aTxt  := {}
STATIC aDone := {}

PROCEDURE Main
   LOCAL nSel  := 1
   LOCAL nKey  := 0
   LOCAL lQuit := .F.

   LoadTodos()
   DrawScreen()
   DO WHILE !lQuit
      DrawList(nSel)
      nKey := INKEY()
      DO CASE
      CASE nKey = 81 .OR. nKey = 113
         lQuit := .T.
      CASE nKey = 5
         IF nSel > 1
            nSel := nSel - 1
         ENDIF
      CASE nKey = 24
         IF nSel < LEN(aTxt)
            nSel := nSel + 1
         ENDIF
      CASE nKey = 65 .OR. nKey = 97
         AddItem()
         IF LEN(aTxt) > 0
            nSel := LEN(aTxt)
         ENDIF
      CASE nKey = 69 .OR. nKey = 101
         EditItem(nSel)
      CASE nKey = 68 .OR. nKey = 100
         DelItem(nSel)
         IF nSel > LEN(aTxt)
            nSel := LEN(aTxt)
         ENDIF
         IF nSel < 1
            nSel := 1
         ENDIF
      CASE nKey = 32
         IF LEN(aTxt) > 0
            IF aDone[nSel] = "*"
               aDone[nSel] := " "
            ELSE
               aDone[nSel] := "*"
            ENDIF
            SaveTodos()
         ENDIF
      ENDCASE
   ENDDO
   SET COLOR TO "W/N"
   CLEAR
RETURN


* ------------------------------------------------------------
* Screen painting
* ------------------------------------------------------------
PROCEDURE DrawScreen
   LOCAL i
   CLEAR
   SET COLOR TO "W+/B"
   @  1,  1 SAY CHR(201) + REPLICATE(CHR(205), 58) + CHR(187)
   @ 18,  1 SAY CHR(200) + REPLICATE(CHR(205), 58) + CHR(188)
   FOR i := 2 TO 17
      @ i,  1 SAY CHR(186)
      @ i, 60 SAY CHR(186)
   NEXT
   @  2,  4 SAY " T O D O   L I S T "
   @ 22,  2 SAY PADR("", 76)
RETURN

PROCEDURE DrawList(nSel)
   LOCAL i
   LOCAL cLine := PADR("", 58)
   FOR i := 1 TO 14
      cLine := PADR("", 58)
      IF i <= LEN(aTxt)
         cLine := " " + aDone[i] + " " + PADR(aTxt[i], 50)
      ENDIF
      IF i = nSel
         SET COLOR TO "W+/R"
      ELSE
         SET COLOR TO "W+/B"
      ENDIF
      @ i + 2, 2 SAY cLine
   NEXT
   SET COLOR TO "W+/B"
   @ 19, 2 SAY PADR("Items: " + LTRIM(STR(LEN(aTxt), 3)) + ;
      "   [A]dd  [E]dit  [D]el  [Space]done  [Arrows]move  [Q]uit", 78)
RETURN

PROCEDURE PromptRow(cMsg)
   @ 22, 2 SAY PADR(cMsg, 76)
RETURN


* ------------------------------------------------------------
* Actions
* ------------------------------------------------------------
PROCEDURE AddItem
   LOCAL cNew := ""
   IF LEN(aTxt) >= 14
      PromptRow("List is full (14 items).")
      RETURN
   ENDIF
   PromptRow("New item (ENTER=save, ESC=cancel):")
   @ 22, 40 GET cNew
   READ
   IF LEN(ALLTRIM(cNew)) > 0
      AADD(aTxt, ALLTRIM(cNew))
      AADD(aDone, " ")
      SaveTodos()
   ENDIF
   PromptRow(PADR("", 76))
RETURN

PROCEDURE EditItem(nSel)
   LOCAL cEdit := ""
   IF LEN(aTxt) = 0
      PromptRow("Nothing to edit.")
      RETURN
   ENDIF
   cEdit := aTxt[nSel]
   PromptRow("Edit item (ENTER=save, ESC=cancel):")
   @ 22, 40 GET cEdit
   READ
   IF LEN(ALLTRIM(cEdit)) > 0
      aTxt[nSel] := ALLTRIM(cEdit)
      SaveTodos()
   ENDIF
   PromptRow(PADR("", 76))
RETURN

PROCEDURE DelItem(nSel)
   IF LEN(aTxt) = 0
      PromptRow("Nothing to delete.")
      RETURN
   ENDIF
   ADEL(aTxt, nSel)
   ADEL(aDone, nSel)
   SaveTodos()
RETURN


* ------------------------------------------------------------
* Persistence (TODO.TXT: done-marker + text per line)
* ------------------------------------------------------------
PROCEDURE LoadTodos
   LOCAL h, cData, nPos, cLine
   h := FOPEN("todo.txt")
   IF h = -1
      RETURN
   ENDIF
   cData := FREAD(h, 64000)
   FCLOSE(h)
   DO WHILE LEN(cData) > 0
      nPos := AT(CHR(10), cData)
      IF nPos = 0
         cLine := cData
         cData := ""
      ELSE
         cLine := LEFT(cData, nPos - 1)
         cData := SUBSTR(cData, nPos + 1)
      ENDIF
      IF RIGHT(cLine, 1) = CHR(13)
         cLine := LEFT(cLine, LEN(cLine) - 1)
      ENDIF
      IF LEN(cLine) > 0
         AADD(aDone, LEFT(cLine, 1))
         AADD(aTxt, SUBSTR(cLine, 2))
      ENDIF
   ENDDO
RETURN

PROCEDURE SaveTodos
   LOCAL h, i
   h := FCREATE("todo.txt")
   IF h = -1
      RETURN
   ENDIF
   FOR i := 1 TO LEN(aTxt)
      FWRITE(h, aDone[i] + aTxt[i] + CHR(13) + CHR(10))
   NEXT
   FCLOSE(h)
RETURN
