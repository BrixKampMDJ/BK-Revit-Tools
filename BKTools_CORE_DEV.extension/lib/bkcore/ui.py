# -*- coding: utf-8 -*-
def launch():
    import clr
    clr.AddReference('PresentationFramework')
    from System.Windows import Window,Thickness
    from System.Windows.Controls import StackPanel,TextBlock,Button
    from System.Windows.Media import SolidColorBrush,ColorConverter
    import bkcore.diagnostics as diag
    win=Window();win.Title='B&K CORE DEV | CORE-01 C';win.Width=760;win.Height=470
    win.MinWidth=580;win.MinHeight=350
    panel=StackPanel();panel.Margin=Thickness(24)
    title=TextBlock();title.Text='B&K CORE DEV';title.FontSize=26
    title.Foreground=SolidColorBrush(ColorConverter.ConvertFromString('#AE2440'))
    panel.Children.Add(title)
    for line in ['CORE-01 Kandidat C | Isoleret udviklingsmiljoe',
                 'Ny pakke: bkcore, bktavler, bkpds, bkdoors, bkadmin',
                 'Ingen Tavler-, PDS- eller Doere-funktioner migreret endnu.',
                 'Ingen JSON, Shared Parameters eller Revit-elementer aendres.',
                 'Legacy-moduler i hukommelsen: '+(', '.join(diag.conflicting_legacy_modules()) or 'ingen registreret')]:
        text=TextBlock();text.Text=line;text.Margin=Thickness(0,16,0,0);text.TextWrapping=1
        panel.Children.Add(text)
    button=Button();button.Content='Luk';button.Width=120;button.Margin=Thickness(0,24,0,0)
    button.Click+=lambda sender,args:win.Close()
    panel.Children.Add(button);win.Content=panel;win.ShowDialog()
