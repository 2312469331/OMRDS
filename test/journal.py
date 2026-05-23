# NX 2306
# Journal created by Administrator on Sun May 10 20:18:11 2026 中国标准时间

#
import math
import NXOpen
def main() : 

    theSession  = NXOpen.Session.GetSession()
    # ----------------------------------------------
    #   菜单：文件(F)->打开(O)...
    # ----------------------------------------------
    basePart1, partLoadStatus1 = theSession.Parts.OpenActiveDisplay("F:\\code\\solid\\biye\\OMRDS\\src\\system\\src\\drawer_stiffened备份4.prt", NXOpen.DisplayPartOption.AllowAdditional)
    
    workPart = theSession.Parts.Work
    displayPart = theSession.Parts.Display
    partLoadStatus1.Dispose()
    theSession.ApplicationSwitchImmediate("UG_APP_MODELING")
    
    markId1 = theSession.SetUndoMark(NXOpen.Session.MarkVisibility.Visible, "Edit Expression")
    
    expression1 = workPart.Expressions.FindObject("底面厚度")
    unit1 = workPart.UnitCollection.FindObject("MilliMeter")
    # User Function call - UF_PART_ask_part_name
    
    workPart.Expressions.EditWithUnits(expression1, unit1, "4")
    
    id1 = theSession.NewestVisibleUndoMark
    
    nErrs1 = theSession.UpdateManager.DoUpdate(id1)
    
    # ----------------------------------------------
    #   菜单：文件(F)->导出(E)->STEP...
    # ----------------------------------------------
    markId2 = theSession.SetUndoMark(NXOpen.Session.MarkVisibility.Visible, "起点")
    
    stepCreator1 = theSession.DexManager.CreateStepCreator()
    
    stepCreator1.ExportAs = NXOpen.StepCreator.ExportAsOption.Ap214
    
    stepCreator1.SettingsFile = "F:\\RUANJIAN\\Siemens\\NX2306\\translators\\step242\\ugstep242.def"
    
    stepCreator1.ObjectTypes.Curves = True
    
    stepCreator1.ObjectTypes.Surfaces = True
    
    stepCreator1.ObjectTypes.Solids = True
    
    stepCreator1.ObjectTypes.FacetBodies = True
    
    stepCreator1.ObjectTypes.PmiData = True
    
    stepCreator1.ExportAs = NXOpen.StepCreator.ExportAsOption.Ap242
    
    stepCreator1.InputFile = "F:\\code\\solid\\biye\\OMRDS\\src\\system\\src\\drawer_stiffened备份4.prt"
    
    stepCreator1.OutputFile = "F:\\code\\solid\\biye\\OMRDS\\model\\drawer_stiffened备份4.stp"
    
    theSession.SetUndoMarkName(markId2, "导出 STEP 文件 对话框")
    
    markId3 = theSession.SetUndoMark(NXOpen.Session.MarkVisibility.Invisible, "导出 STEP 文件")
    
    theSession.DeleteUndoMark(markId3, None)
    
    markId4 = theSession.SetUndoMark(NXOpen.Session.MarkVisibility.Invisible, "导出 STEP 文件")
    
    stepCreator1.OutputFile = "F:\\code\\solid\\biye\\OMRDS\\src\\system\\src\\drawer_stiffened备份4.stp"
    
    stepCreator1.FileSaveFlag = False
    
    stepCreator1.LayerMask = "1-256"
    
    stepCreator1.ExportAs = NXOpen.StepCreator.ExportAsOption.Ap242ED2
    
    stepCreator1.ProcessHoldFlag = True
    
    nXObject1 = stepCreator1.Commit()
    
    theSession.DeleteUndoMark(markId4, None)
    
    stepCreator1.Destroy()
    
    rotMatrix2 = NXOpen.Matrix3x3()
    
    # ----------------------------------------------
    #   菜单：工具(T)->自动化(A)->操作记录(J)->停止录制(S)
    # ----------------------------------------------
    
if __name__ == '__main__':
    main()