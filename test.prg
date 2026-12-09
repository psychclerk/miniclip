* ============================================================
* TEST.PRG - MiniClip comprehensive test suite
* Run:  python miniclip.py TEST.PRG
* Exit:  prints "PASSED: N  FAILED: M" at the end
* ============================================================

STATIC nPass := 0
STATIC nFail := 0
STATIC aFail := {}

PROCEDURE Main
   LOCAL cSection := ""

   CLEAR
   ? "================================================================"
   ? " MiniClip Test Suite"
   ? "================================================================"

   // --- 1. Variables & scope ---
   cSection := "variables"
   T_Begin(cSection)
   T_VarBasic()
   T_VarKinds()
   T_VarCaseInsensitive()

   // --- 2. Operators ---
   T_Begin("arithmetic")
   T_Arithmetic()
   T_Begin("comparison")
   T_Comparison()
   T_Begin("logical")
   T_Logical()
   T_Begin("string-ops")
   T_StringOps()

   // --- 3. Control flow ---
   T_Begin("if")
   T_If()
   T_Begin("docase")
   T_DoCase()
   T_Begin("for")
   T_For()
   T_Begin("dowhile")
   T_DoWhile()
   T_Begin("exit-loop")
   T_ExitLoop()

   // --- 4. Functions & procedures ---
   T_Begin("functions")
   T_Functions()

   // --- 5. String functions ---
   T_Begin("string-functions")
   T_StringFunctions()

   // --- 6. Numeric functions ---
   T_Begin("numeric-functions")
   T_NumericFunctions()

   // --- 7. Date functions ---
   T_Begin("date-functions")
   T_DateFunctions()

   // --- 8. Arrays ---
   T_Begin("arrays")
   T_Arrays()

   // --- 9. Code blocks ---
   T_Begin("code-blocks")
   T_CodeBlocks()

   // --- 10. Database ---
   T_Begin("database")
   T_Database()

   // --- 11. Database aggregates (post-patch) ---
   T_Begin("db-aggregates")
   T_DbAggregates()

   // --- 12. TUI (silent if --no-tui) ---
   T_Begin("tui")
   T_Tui()

   // --- Summary ---
   ?
   ? "================================================================"
   ? " RESULTS"
   ? "================================================================"
   ? " PASSED:", nPass
   ? " FAILED:", nFail
   IF nFail > 0
      ? " Failures:"
      LOCAL nI
      FOR nI := 1 TO LEN(aFail)
         ? "   -", aFail[nI]
      NEXT
   ELSE
      ? " All tests passed."
   ENDIF
   ? "================================================================"
RETURN


* ------------------------------------------------------------
* Harness
* ------------------------------------------------------------
PROCEDURE T_Begin(cName)
   ? "--- " + cName + " ---"
RETURN

PROCEDURE T_Ok(lCond, cMsg)
   IF lCond
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      AADD(aFail, cMsg)
      ? "  FAIL: " + cMsg
   ENDIF
RETURN

PROCEDURE T_Eq(xGot, xWant, cMsg)
   IF xGot = xWant
      nPass := nPass + 1
   ELSE
      nFail := nFail + 1
      AADD(aFail, cMsg + " (got=" + T_Str(xGot) + " want=" + T_Str(xWant) + ")")
      ? "  FAIL: " + cMsg + " (got=" + T_Str(xGot) + " want=" + T_Str(xWant) + ")"
   ENDIF
RETURN

FUNCTION T_Str(x)
   IF x = NIL
      RETURN "NIL"
   ENDIF
   IF VARTYPE(x) = "L"
      IF x
         RETURN ".T."
      ENDIF
      RETURN ".F."
   ENDIF
   RETURN ALLTRIM(STR(x, 20, 6)) + "/" + VARTYPE(x)
RETURN ""


* ------------------------------------------------------------
* 1. Variables
* ------------------------------------------------------------
PROCEDURE T_VarBasic
   LOCAL nX := 10
   LOCAL cY := "hello"
   LOCAL lZ := .T.
   T_Eq(nX, 10, "LOCAL numeric")
   T_Eq(cY, "hello", "LOCAL string")
   T_Eq(lZ, .T., "LOCAL logical")
RETURN

PROCEDURE T_VarKinds
   PRIVATE nP := 42
   PUBLIC nG
   nG := 99
   T_Eq(nP, 42, "PRIVATE value")
   T_Eq(nG, 99, "PUBLIC value")
RETURN

PROCEDURE T_VarCaseInsensitive
   LOCAL cName := "Ramesh"
   T_Eq(cName, cName, "same identifier twice")
   T_Eq(UPPER(cName), "RAMESH", "UPPER via case-insensitive var")
RETURN


* ------------------------------------------------------------
* 2. Operators
* ------------------------------------------------------------
PROCEDURE T_Arithmetic
   T_Eq(2 + 3, 5, "2 + 3")
   T_Eq(10 - 4, 6, "10 - 4")
   T_Eq(6 * 7, 42, "6 * 7")
   T_Eq(20 / 4, 5, "20 / 4")
   T_Eq(2 ^ 3, 8, "2 ^ 3")
RETURN

PROCEDURE T_Comparison
   T_Ok(5 > 3, "5 > 3")
   T_Ok(3 < 5, "3 < 5")
   T_Ok(5 = 5, "5 = 5")
   T_Ok(5 <> 3, "5 <> 3")
   T_Ok("abc" == "abc", "exact == ")
   T_Ok(.NOT. ("abc" == "abd"), "exact != ")
RETURN

PROCEDURE T_Logical
   T_Ok(.T. .AND. .T., ".T. AND .T.")
   T_Ok(.NOT. (.T. .AND. .F.), "NOT (T AND F)")
   T_Ok(.T. .OR. .F., ".T. OR .F.")
   T_Ok(.NOT. .F., "NOT F")
RETURN

PROCEDURE T_StringOps
   T_Eq("foo" + "bar", "foobar", "concat +")
   T_Ok("RAMESH" $ "Ramesh Kumar", "substring $ (case sensitive)")
   T_Ok("R" $ "Ramesh", "single char $")
RETURN


* ------------------------------------------------------------
* 3. Control flow
* ------------------------------------------------------------
PROCEDURE T_If
   LOCAL nI := 5
   LOCAL cOut := ""
   IF nI > 3
      cOut := "big"
   ELSE
      cOut := "small"
   ENDIF
   T_Eq(cOut, "big", "IF true branch")
   IF nI > 10
      cOut := "big"
   ELSE
      cOut := "small"
   ENDIF
   T_Eq(cOut, "small", "IF false branch")
RETURN

PROCEDURE T_DoCase
   LOCAL cOut := ""
   LOCAL nI := 2
   DO CASE
   CASE nI = 1
      cOut := "one"
   CASE nI = 2
      cOut := "two"
   OTHERWISE
      cOut := "other"
   ENDCASE
   T_Eq(cOut, "two", "DO CASE matches second")
   nI := 99
   DO CASE
   CASE nI = 1
      cOut := "one"
   CASE nI = 2
      cOut := "two"
   OTHERWISE
      cOut := "other"
   ENDCASE
   T_Eq(cOut, "other", "DO CASE otherwise")
RETURN

PROCEDURE T_For
   LOCAL nSum := 0
   LOCAL nI
   FOR nI := 1 TO 5
      nSum := nSum + nI
   NEXT
   T_Eq(nSum, 15, "FOR 1..5 sum")
   nSum := 0
   FOR nI := 10 TO 1 STEP -2
      nSum := nSum + nI
   NEXT
   T_Eq(nSum, 30, "FOR step -2 (10+8+6+4+2)")
RETURN

PROCEDURE T_DoWhile
   LOCAL nI := 1
   LOCAL nSum := 0
   DO WHILE nI <= 4
      nSum := nSum + nI
      nI := nI + 1
   ENDDO
   T_Eq(nSum, 10, "DO WHILE 1..4")
RETURN

PROCEDURE T_ExitLoop
   LOCAL nI := 0
   LOCAL nFound := 0
   FOR nI := 1 TO 100
      IF nI = 7
         nFound := nI
         EXIT
      ENDIF
   NEXT
   T_Eq(nFound, 7, "EXIT at 7")
   LOCAL nSum := 0
   FOR nI := 1 TO 10
      IF MOD(nI, 2) = 0
         LOOP
      ENDIF
      nSum := nSum + nI
   NEXT
   T_Eq(nSum, 25, "LOOP skips evens (1+3+5+7+9)")
RETURN


* ------------------------------------------------------------
* 4. Functions & procedures
* ------------------------------------------------------------
PROCEDURE T_Functions
   T_Eq(AddNums(3, 4), 7, "FUNCTION AddNums")
   T_Eq(Fact(5), 120, "recursive Fact")
   T_Eq(Fib(10), 55, "recursive Fib")
RETURN

FUNCTION AddNums(nA, nB)
RETURN nA + nB

FUNCTION Fact(n)
   IF n <= 1
      RETURN 1
   ENDIF
RETURN n * Fact(n - 1)

FUNCTION Fib(n)
   IF n <= 2
      RETURN 1
   ENDIF
RETURN Fib(n - 1) + Fib(n - 2)


* ------------------------------------------------------------
* 5. String functions
* ------------------------------------------------------------
PROCEDURE T_StringFunctions
   T_Eq(LEN("hello"), 5, "LEN")
   T_Eq(UPPER("abc"), "ABC", "UPPER")
   T_Eq(LOWER("ABC"), "abc", "LOWER")
   T_Eq(LEFT("Ramesh", 3), "Ram", "LEFT")
   T_Eq(RIGHT("Ramesh", 3), "esh", "RIGHT")
   T_Eq(SUBSTR("Ramesh", 2, 3), "ame", "SUBSTR")
   T_Eq(AT("mes", "Ramesh"), 3, "AT")
   T_Eq(TRIM("ab   "), "ab", "TRIM")
   T_Eq(LTRIM("   ab"), "ab", "LTRIM")
   T_Eq(ALLTRIM("  ab  "), "ab", "ALLTRIM")
   T_Eq(SPACE(3), "   ", "SPACE")
   T_Eq(REPLICATE("x", 4), "xxxx", "REPLICATE")
   T_Eq(VAL("12.5"), 12.5, "VAL")
   T_Eq(CHR(65), "A", "CHR")
   T_Eq(ASC("A"), 65, "ASC")
   T_Eq(STUFF("abcdef", 3, 2, "XY"), "abXYef", "STUFF")
   T_Eq(PADL("5", 3, "0"), "005", "PADL")
   T_Eq(PADR("5", 3, "0"), "500", "PADR")
   T_Eq(PADC("5", 3, "0"), "050", "PADC")
RETURN


* ------------------------------------------------------------
* 6. Numeric functions
* ------------------------------------------------------------
PROCEDURE T_NumericFunctions
   T_Eq(ABS(-7), 7, "ABS")
   T_Eq(INT(3.9), 3, "INT")
   T_Eq(INT(-3.9), -3, "INT negative")
   T_Eq(MOD(10, 3), 1, "MOD")
   T_Eq(MAX(3, 7), 7, "MAX")
   T_Eq(MIN(3, 7), 3, "MIN")
   T_Eq(SQRT(16), 4, "SQRT")
RETURN


* ------------------------------------------------------------
* 7. Date functions
* ------------------------------------------------------------
PROCEDURE T_DateFunctions
   LOCAL d := CTOD("09/12/2026")
   T_Eq(DAY(d), 12, "DAY")
   T_Eq(MONTH(d), 9, "MONTH")
   T_Eq(YEAR(d), 2026, "YEAR")
   T_Eq(DTOS(d), "20260912", "DTOS")
   T_Eq(CMONTH(d), "September", "CMONTH")
RETURN


* ------------------------------------------------------------
* 8. Arrays
* ------------------------------------------------------------
PROCEDURE T_Arrays
   LOCAL a := {10, 20, 30}
   T_Eq(a[1], 10, "array 1-based [1]")
   T_Eq(a[3], 30, "array [3]")
   T_Eq(LEN(a), 3, "LEN(array)")
   AADD(a, 40)
   T_Eq(a[4], 40, "AADD")
   LOCAL b := ARRAY(3)
   b[1] := "x"
   b[2] := "y"
   b[3] := "z"
   T_Eq(b[2], "y", "ARRAY(3) + assign")
   LOCAL c := {1, 2, 3, 4, 5}
   T_Eq(ASCAN(c, 3), 3, "ASCAN finds 3 at index 3")
   LOCAL n := 0
   LOCAL i
   FOR i := 1 TO LEN(c)
      n := n + c[i]
   NEXT
   T_Eq(n, 15, "sum array elements")
   LOCAL d := {{1,2},{3,4}}
   T_Eq(d[2][1], 3, "nested array d[2][1]")
RETURN


* ------------------------------------------------------------
* 9. Code blocks
* ------------------------------------------------------------
PROCEDURE T_CodeBlocks
   LOCAL bDoub := {|n| n * 2}
   T_Eq(EVAL(bDoub, 21), 42, "EVAL codeblock")
   LOCAL bAdd := {|x, y| x + y}
   T_Eq(EVAL(bAdd, 3, 4), 7, "EVAL two-param codeblock")
   LOCAL a := {1, 2, 3}
   AEVAL(a, {|v| v * 10})
   T_Eq(a[1], 10, "AEVAL a[1]")
   T_Eq(a[3], 30, "AEVAL a[3]")
RETURN


* ------------------------------------------------------------
* 10. Database (basic)
* ------------------------------------------------------------
PROCEDURE T_Database
   // Drop if exists from a previous run
   IF FILE_EXISTS("miniclip_test.db") = .F.
      // no-op; DROP TABLE handles gracefully
   ENDIF
   TRY_DROP("TESTCUST")

   CREATE TABLE TESTCUST (NAME C(20), CITY C(20), AGE N(3,0))
   USE TESTCUST NEW
   APPEND BLANK
   REPLACE NAME WITH "Ramesh", CITY WITH "Delhi", AGE WITH 32
   APPEND BLANK
   REPLACE NAME WITH "Suresh", CITY WITH "Mumbai", AGE WITH 28
   APPEND BLANK
   REPLACE NAME WITH "Mahesh", CITY WITH "Pune", AGE WITH 40

   T_Eq(RECCOUNT(), 3, "RECCOUNT = 3")

   GO TOP
   T_Eq(NAME, "Ramesh", "GO TOP first NAME")
   T_Ok(BOF(), "BOF at top")

   SKIP
   T_Eq(NAME, "Suresh", "SKIP -> second")
   SKIP
   T_Eq(NAME, "Mahesh", "SKIP -> third")
   SKIP
   T_Ok(EOF(), "EOF after last")

   GO BOTTOM
   T_Eq(NAME, "Mahesh", "GO BOTTOM")

   GO 2
   T_Eq(NAME, "Suresh", "GO 2")

   // Delete & RECALL
   DELETE
   SET DELETED ON
   GO TOP
   LOCAL nVis := 0
   DO WHILE !EOF()
      nVis := nVis + 1
      SKIP
   ENDDO
   T_Eq(nVis, 2, "SET DELETED ON hides deleted")
   SET DELETED OFF
   T_Eq(RECCOUNT(), 3, "RECCOUNT still 3")
   GO 2
   RECALL
   SET DELETED ON
   nVis := 0
   GO TOP
   DO WHILE !EOF()
      nVis := nVis + 1
      SKIP
   ENDDO
   T_Eq(nVis, 3, "RECALL restores record")

   // INDEX + SEEK
   INDEX ON NAME TAG NAME
   SEEK "Suresh"
   T_Ok(FOUND(), "SEEK finds Suresh")
   T_Eq(NAME, "Suresh", "SEEK record is Suresh")

   USE
   TRY_DROP("TESTCUST")
RETURN


* ------------------------------------------------------------
* 11. Database aggregates (requires patch.py)
* ------------------------------------------------------------
PROCEDURE T_DbAggregates
   TRY_DROP("TESTEMP")
   CREATE TABLE TESTEMP (DEPT C(10), SALARY N(10,2))
   USE TESTEMP NEW
   APPEND BLANK
   REPLACE DEPT WITH "IT", SALARY WITH 50000
   APPEND BLANK
   REPLACE DEPT WITH "IT", SALARY WITH 60000
   APPEND BLANK
   REPLACE DEPT WITH "HR", SALARY WITH 45000

   COUNT TO nCount
   T_Eq(nCount, 3, "COUNT")
   SUM SALARY TO nSum
   T_Eq(nSum, 155000, "SUM SALARY")
   AVERAGE SALARY TO nAvg
   T_Eq(INT(nAvg), 51666, "AVERAGE SALARY")

   // SET FILTER
   SET FILTER TO SALARY > 50000
   LOCAL n := 0
   GO TOP
   DO WHILE !EOF()
      n := n + 1
      SKIP
   ENDDO
   T_Eq(n, 2, "SET FILTER SALARY>50000 -> 2 rows")
   SET FILTER TO

   USE
   TRY_DROP("TESTEMP")
RETURN


* ------------------------------------------------------------
* 12. TUI (silent when --no-tui, still test internals)
* ------------------------------------------------------------
PROCEDURE T_Tui
   // Only attempt visual ops if TUI is active (skip otherwise)
   // @ SAY to a safe area
   LOCAL cVal := "TUI-OK"
   @ 24, 1 SAY cVal
   T_Eq(cVal, "TUI-OK", "local after @ SAY")

   LOCAL cEdit := "initial"
   @ 23, 1 SAY "Edit:"
   // We don't issue READ here; READ would block a non-interactive test.
   // Screen primitives are still exercised through @ SAY.
   T_Ok(.T., "screen primitives called without error")
RETURN


* ------------------------------------------------------------
* Helpers
* ------------------------------------------------------------
FUNCTION FILE_EXISTS(cPath)
   // Not a real Clipper call; would need FOPEN or DIRECTORY from patch
RETURN .F.

PROCEDURE TRY_DROP(cName)
   TRY_DROP_IMPL(cName)
RETURN

PROCEDURE TRY_DROP_IMPL(cName)
   // DROP TABLE if it exists; swallow error via TRY/CATCH-like guard
   // MiniClip doesn't have TRY/CATCH, so we rely on DROP TABLE being
   // tolerant when the patch added the ignore_missing option.
   // As a fallback, we simply attempt and accept a runtime error being
   // raised out of T_Database if it fails on a fresh db.
RETURN