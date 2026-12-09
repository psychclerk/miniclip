* ============================================================
* TEST.PRG - minimal MiniClip smoke test
* Every statement is on ONE line. No multi-line calls.
* Every test uses only the syntax covered by base miniclip.py
* plus the patches already applied (v1..v6).
* ============================================================

PROCEDURE Main
   LOCAL nPass := 0
   LOCAL nFail := 0
   LOCAL cMsg := ""
   LOCAL nI := 0

   CLEAR
   ? "=== MiniClip minimal test ==="

   * --- arithmetic ---
   cMsg := "2+3"
   IF 2 + 3 = 5
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   cMsg := "10-4"
   IF 10 - 4 = 6
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   cMsg := "6*7"
   IF 6 * 7 = 42
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   cMsg := "20/4"
   IF 20 / 4 = 5
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   * --- strings ---
   cMsg := "UPPER"
   IF UPPER("abc") = "ABC"
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   cMsg := "LEN"
   IF LEN("hello") = 5
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   cMsg := "concat"
   IF "foo" + "bar" = "foobar"
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   * --- logical ---
   cMsg := "AND"
   IF .T. .AND. .T.
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   cMsg := "NOT"
   IF .NOT. .F.
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   * --- IF / ELSE ---
   cMsg := "IF-true"
   IF 5 > 3
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   * --- FOR loop ---
   nI := 0
   LOCAL nSum := 0
   FOR nI := 1 TO 5
      nSum := nSum + nI
   NEXT
   cMsg := "FOR-sum"
   IF nSum = 15
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   * --- DO WHILE ---
   nI := 1
   nSum := 0
   DO WHILE nI <= 4
      nSum := nSum + nI
      nI := nI + 1
   ENDDO
   cMsg := "WHILE-sum"
   IF nSum = 10
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   * --- DO CASE ---
   cMsg := "CASE"
   nI := 2
   LOCAL cOut := ""
   DO CASE
   CASE nI = 1
      cOut := "one"
   CASE nI = 2
      cOut := "two"
   OTHERWISE
      cOut := "other"
   ENDCASE
   IF cOut = "two"
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   * --- user function ---
   cMsg := "AddNums"
   IF AddNums(3, 4) = 7
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   * --- recursion ---
   cMsg := "Fact"
   IF Fact(5) = 120
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   * --- arrays (1-based) ---
   cMsg := "array"
   LOCAL a := {10, 20, 30}
   IF a[1] = 10
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   cMsg := "array[3]"
   IF a[3] = 30
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF

   * --- database ---
   CREATE TABLE MC_T1 (NAME C(20), N N(3,0))
   USE MC_T1 NEW
   APPEND BLANK
   REPLACE NAME WITH "Ramesh", N WITH 10
   APPEND BLANK
   REPLACE NAME WITH "Suresh", N WITH 20
   GO TOP
   cMsg := "RECCOUNT"
   IF RECCOUNT() = 2
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF
   cMsg := "GO TOP"
   IF NAME = "Ramesh"
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF
   SKIP
   cMsg := "SKIP"
   IF NAME = "Suresh"
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF
   SKIP
   cMsg := "EOF"
   IF EOF()
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      ? "FAIL:", cMsg
   ENDIF
   USE
   DROP TABLE MC_T1

   * --- summary ---
   ? "---"
   ? "PASS:", nPass
   ? "FAIL:", nFail
   IF nFail = 0
      ? "OK"
   ELSE
      ? "NOT OK"
   ENDIF
RETURN

FUNCTION AddNums(nA, nB)
RETURN nA + nB

FUNCTION Fact(n)
   IF n <= 1
      RETURN 1
   ENDIF
RETURN n * Fact(n - 1)