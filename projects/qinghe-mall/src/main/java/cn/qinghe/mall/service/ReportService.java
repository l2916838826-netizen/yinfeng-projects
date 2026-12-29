package cn.qinghe.mall.service;

import cn.qinghe.mall.mapper.ReportMapper;
import cn.qinghe.mall.model.Models.*;
import java.io.*;
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;
import org.apache.poi.ss.usermodel.*;
import org.apache.poi.ss.util.CellRangeAddress;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.springframework.stereotype.Service;

@Service
public class ReportService {
    private final ReportMapper db;
    private final Clock clock;
    public ReportService(ReportMapper db,Clock clock) { this.db=db; this.clock=clock; }

    public Report report(int span) {
        if(span<1 || span>90) throw cn.qinghe.mall.api.BusinessException.bad("仅支持最近 1 至 90 天");
        var end=LocalDate.now(clock).plusDays(1);
        var first=end.minusDays(span);
        var from=first.atStartOfDay();
        var to=end.atStartOfDay();
        var found=db.days(from,to).stream().collect(Collectors.toMap(Day::date,d->d));
        var days=first.datesUntil(end).map(LocalDate::toString)
            .map(date->found.getOrDefault(date,new Day(date,0,0,0,0))).toList();
        return new Report(db.summary(),days,db.rank(from,to));
    }

    public byte[] excel(int span) throws IOException {
        Report report=report(span);
        try (var book=new XSSFWorkbook(); var out=new ByteArrayOutputStream()) {
            var money=book.createCellStyle();
            money.setDataFormat(book.createDataFormat().getFormat("#,##0.00"));
            Sheet daily=table(book,"每日经营","日期","下单笔数","有效支付笔数","实收金额（元）","新增顾客");
            int index=1;
            for(Day day:report.days()) {
                Row row=daily.createRow(index++);
                row.createCell(0).setCellValue(day.date());
                row.createCell(1).setCellValue(day.orders());
                row.createCell(2).setCellValue(day.paid());
                amount(row,3,day.revenue(),money);
                row.createCell(4).setCellValue(day.newUsers());
            }
            var total=daily.createRow(index);
            total.createCell(0).setCellValue("合计");
            total.createCell(1).setCellValue(report.days().stream().mapToLong(Day::orders).sum());
            total.createCell(2).setCellValue(report.days().stream().mapToLong(Day::paid).sum());
            amount(total,3,report.days().stream().mapToLong(Day::revenue).sum(),money);
            total.createCell(4).setCellValue(report.days().stream().mapToLong(Day::newUsers).sum());
            Sheet top=table(book,"商品销量","排名","商品名称","销量（份）","销售额（元，未含运费）");
            top.setColumnWidth(1,36*256);
            top.setColumnWidth(3,28*256);
            index=1;
            for(Rank item:report.top()) {
                var row=top.createRow(index);
                row.createCell(0).setCellValue(index++);
                row.createCell(1).setCellValue(item.name());
                row.createCell(2).setCellValue(item.quantity());
                amount(row,3,item.revenue(),money);
            }
            book.write(out);
            return out.toByteArray();
        }
    }

    private Sheet table(Workbook book,String name,String... columns) {
        Sheet sheet=book.createSheet(name);
        sheet.createFreezePane(0,1);
        var row=sheet.createRow(0);
        row.setHeightInPoints(25);
        var style=book.createCellStyle();
        var font=book.createFont();
        font.setColor(IndexedColors.WHITE.getIndex());
        font.setBold(true);
        style.setFont(font);
        style.setFillForegroundColor(IndexedColors.SEA_GREEN.getIndex());
        style.setFillPattern(FillPatternType.SOLID_FOREGROUND);
        style.setVerticalAlignment(VerticalAlignment.CENTER);
        for(int i=0;i<columns.length;i++) {
            var cell=row.createCell(i);
            cell.setCellValue(columns[i]);
            cell.setCellStyle(style);
            sheet.setColumnWidth(i,20*256);
        }
        sheet.setAutoFilter(new CellRangeAddress(0,0,0,columns.length-1));
        return sheet;
    }

    private void amount(Row row,int col,long cents,CellStyle style) {
        var cell=row.createCell(col);
        cell.setCellValue(cents/100.0);
        cell.setCellStyle(style);
    }
}
