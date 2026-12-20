{
    {
        var globalHoist: number = 42;
        let innerOnly: number = 1;
        innerOnly;
    }
    var secondHoist: string = "ok";
    {
        var globalHoist: number = 99;
    }
}
globalHoist;
secondHoist;
